"""成果：成果上传、审核、下载、展示等业务逻辑。"""
import os
import shutil
import json
import zipfile
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from flask import current_app
from sqlalchemy import func

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.achievement import Achievement, AchievementMemberScore, AchievementVersion
from app.models.team import Team, TeamMember
from app.models.topic import IndicatorPoint, Topic, TopicSelection
from app.models.user import User
from app.services.team_service import _teacher_can_access_team
from app.utils.upload_util import validate_upload_file

# 最大文件大小
MAX_FILE_SIZE_BYTES = 1024 * 1024 * 200  # 200MB
# 预览文本扩展名
PREVIEW_TEXT_EXTS = {".txt", ".md", ".py", ".js", ".ts", ".json", ".csv", ".log", ".yml", ".yaml"}
PREVIEW_INLINE_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".txt", ".md"}
# 成果包允许的扩展名
PACKAGE_ALLOWED_EXTS = {
    "document": {".doc", ".docx", ".txt"},
    "source": {".zip"},
    "video": {".mp4"},
    "ppt": {".ppt"},
}
PACKAGE_LABELS = {
    "document": "文档",
    "source": "源码包",
    "video": "演示视频",
    "ppt": "PPT",
}

# 获取团队审核指标点（成果仅关联课程大纲中权重最大的一个指标点）
def resolve_team_review_indicators(team_id):
    # 获取团队选择
    sel = TopicSelection.query.filter_by(team_id=team_id).first()
    # 如果团队选择不存在，则返回空列表
    if not sel:
        return []
    # 获取课题
    topic = Topic.query.get(sel.topic_id)
    # 如果课题不存在，则返回空列表
    if not topic:
        return []
    # 指标点由课题所属课程大纲统一维护；成果只取权重最大的一个指标点
    if topic.outline_id:
        ind = (
            IndicatorPoint.query.filter_by(outline_id=topic.outline_id)
            .order_by(
                IndicatorPoint.weight.desc(),
                IndicatorPoint.sort_order.asc(),
                IndicatorPoint.id.asc(),
            )
            .first()
        )
        return [ind] if ind else []
    return []

# 获取指标点元数据
def _indicator_meta(ind):
    return {
        "id": ind.id,
        "indicator_no": ind.indicator_no or "",
        "name": ind.name or "",
        "description": (ind.description or ind.name or "")[:500],
        "weight": float(ind.weight or 0),
        "course_objective": ind.course_objective or "",
    }

# 规范化指标点得分输入
def _normalize_indicator_score_input(raw):
    # 如果原始值为空，则返回None
    if raw is None or raw == "":
        return None
    # 返回浮点数
    return float(raw)


def _validate_score_input(raw, field_name):
    try:
        score = float(raw)
    except (TypeError, ValueError):
        raise BusinessError(f"{field_name}须为数字", 400)
    if score < 0 or score > 100:
        raise BusinessError(f"{field_name}须在 0-100 之间", 400)
    return score


def _achievement_member_final_score(team_score, individual_score, weight_percent=100.0):
    value = float(team_score) * 0.5 + float(individual_score) * 0.5
    return round(max(0.0, min(100.0, value)), 2)


def _team_member_items(team_id):
    rows = []
    for binding in TeamMember.query.filter_by(team_id=team_id).all():
        user = binding.user or User.query.get(binding.user_id)
        rows.append(
            {
                "user_id": binding.user_id,
                "name": (user.name or user.username) if user else "",
                "username": user.username if user else "",
                "student_no": user.student_no if user else "",
                "is_leader": bool(binding.is_leader),
            }
        )
    return sorted(rows, key=lambda x: (str(x.get("student_no") or ""), int(x["user_id"])))


def _achievement_member_scores_map(achievement_id):
    achievement = Achievement.query.get(achievement_id)
    rows = AchievementMemberScore.query.filter_by(achievement_id=achievement_id).all()
    return {str(row.user_id): _achievement_member_score_dict(achievement, row) for row in rows}


def _achievement_member_score_dict(achievement, row):
    item = row.to_dict()
    item["weight_percent"] = 100.0
    if achievement and achievement.review_score is not None:
        item["final_score"] = _achievement_member_final_score(
            achievement.review_score, row.individual_score
        )
    return item

# 解析保存的指标点得分
def _parse_saved_indicator_scores(achievement):
    # 如果成果不存在，则返回空字典
    if not achievement or not achievement.review_indicator_scores_json:
        return {}
    # 尝试加载JSON数据
    try:
        data = json.loads(achievement.review_indicator_scores_json)
    # 如果JSON解析失败，则返回空字典
    except json.JSONDecodeError:
        return {}
    # 创建输出字典
    out = {}
    # 遍历JSON数据
    for k, v in data.items():
        # 尝试将键转换为整数
        try:
            ik = int(k)
        # 如果转换失败，则跳过
        except (TypeError, ValueError):
            continue
        # 规范化指标点得分输入
        parsed = _normalize_indicator_score_input(v)
        # 如果规范化后的值不为空，则添加到输出字典
        if parsed is not None:
            out[ik] = parsed
    return out

# 计算加权总分
def _compute_weighted_total(indicators, scores_by_id):
    # 计算加权总分
    total = 0.0
    if len(indicators or []) == 1:
        raw = scores_by_id.get(indicators[0].id)
        return round(float(raw or 0), 2)
    for ind in indicators:
        # 获取指标点得分
        raw = scores_by_id.get(ind.id)
        # 如果得分为空，则跳过
        if raw is None:
            continue
        # 计算加权得分
        w = float(ind.weight or 0)
        total += float(raw) * (w / 100.0)
    # 返回加权总分
    return round(total, 2)

# 构建指标点分解
def build_indicator_breakdown(achievement, indicators):
    # 如果指标点为空，则返回None
    if not indicators:
        return None
    # 解析保存的指标点得分
    scores = _parse_saved_indicator_scores(achievement) if achievement else {}
    # 如果指标点得分为空，则返回None
    if not scores:
        return None
    # 创建输出列表
    lines = []
    # 遍历指标点
    for ind in indicators:
        # 获取指标点得分
        raw = scores.get(ind.id)
        # 计算加权得分
        w = float(ind.weight or 0)
        if len(indicators) == 1:
            weighted = round(float(raw), 2) if raw is not None else None
        else:
            weighted = round(float(raw) * (w / 100.0), 2) if raw is not None else None
        # 构建指标点元数据
        meta = _indicator_meta(ind)
        # 添加指标点得分
        meta["raw_score"] = raw
        # 添加加权得分
        meta["weighted_score"] = weighted
        # 添加到输出列表
        lines.append(meta)
    # 计算加权总分
    total = _compute_weighted_total(indicators, scores) if scores else None
    # 返回加权总分
    return {"lines": lines, "total_score": total}

# 获取学生团队
def _get_student_team(user_id):
    # 获取团队成员绑定
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    # 未加入团队
    if not binding:
        raise BusinessError("请先加入团队", 400)
    # 获取团队
    team = Team.query.get(binding.team_id)
    # 团队不存在
    if not team:
        raise BusinessError("团队不存在", 404)
    return team

# 获取团队成员绑定
def _get_team_member_binding(user_id):
    # 获取团队成员绑定
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    # 未加入团队
    if not binding:
        raise BusinessError("请先加入团队", 400)
    # 获取团队
    team = Team.query.get(binding.team_id)
    # 团队不存在
    if not team:
        raise BusinessError("团队不存在", 404)
    # 返回团队和团队成员绑定
    return team, binding

# 获取存储基础目录
def _get_storage_base_dir():
    # 获取存储基础目录
    base_dir = os.path.join(current_app.root_path, "uploads", "achievements")
    # 创建目录
    os.makedirs(base_dir, exist_ok=True)
    # 返回存储基础目录
    return base_dir

# 确保某个团队一定拥有一个成果对象
def _ensure_achievement(user_id, team_id):
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team_id).first()
    # 成果存在
    if achievement:
        return achievement
    # 创建新成果
    achievement = Achievement(team_id=team_id, created_by=user_id, status="draft")
    # 添加成果
    db.session.add(achievement)
    # 刷新成果
    db.session.flush()
    return achievement

# 判断成果是否可修改
def _assert_can_modify_achievement(achievement):
    # 成果存在且已完成评分
    if achievement and achievement.review_completed:
        raise BusinessError("教师已完成评分，当前成果不可再修改上传", 400)

# 创建新版本
def _new_version(achievement, user_id, file_path, original_name, file_size, mime_type):
    # 获取最大版本号
    max_no = (
        db.session.query(func.max(AchievementVersion.version_no))
        .filter(AchievementVersion.achievement_id == achievement.id)
        .scalar()
        or 0
    )
    # 获取下一个版本号
    next_no = max(int(achievement.current_version_no or 0), int(max_no)) + 1
    # 创建新版本
    version = AchievementVersion(
        achievement_id=achievement.id,
        version_no=next_no,
        file_path=file_path,
        original_name=original_name,
        file_size=file_size,
        mime_type=mime_type,
        uploaded_by=user_id,
    )
    db.session.add(version)
    # 更新成果
    achievement.current_version_no = next_no
    achievement.current_file_path = file_path
    achievement.current_original_name = original_name
    achievement.current_file_size = file_size
    achievement.current_mime_type = mime_type or ""
    achievement.status = "draft"
    achievement.review_comment = ""
    achievement.review_score = None
    achievement.review_indicator_scores_json = None
    achievement.review_completed = False
    AchievementMemberScore.query.filter_by(achievement_id=achievement.id).delete()
    achievement.reviewer_id = None
    achievement.reviewed_at = None
    achievement.current_package_json = None

# 创建新成果包版本  
def _new_package_version(achievement, user_id, package_files):
    # 获取最大版本号
    max_no = (
        db.session.query(func.max(AchievementVersion.version_no))
        .filter(AchievementVersion.achievement_id == achievement.id)
        .scalar()
        or 0
    )
    # 获取下一个版本号
    next_no = max(int(achievement.current_version_no or 0), int(max_no)) + 1
    # 创建新成果包版本
    package_json = json.dumps(package_files, ensure_ascii=False)
    version = AchievementVersion(
        achievement_id=achievement.id,
        version_no=next_no,
        file_path=package_files[0]["stored_path"],
        original_name="成果包",
        file_size=sum(int(item.get("file_size") or 0) for item in package_files),
        mime_type="application/achievement-package",
        package_json=package_json,
        uploaded_by=user_id,
    )
    # 添加成果包版本
    db.session.add(version)
    # 更新成果
    achievement.current_version_no = next_no
    achievement.current_file_path = package_files[0]["stored_path"]
    achievement.current_original_name = "成果包"
    achievement.current_file_size = sum(int(item.get("file_size") or 0) for item in package_files)
    achievement.current_mime_type = "application/achievement-package"
    achievement.current_package_json = package_json
    achievement.status = "draft"
    achievement.review_comment = ""
    achievement.review_score = None
    achievement.review_indicator_scores_json = None
    achievement.review_completed = False
    AchievementMemberScore.query.filter_by(achievement_id=achievement.id).delete()
    achievement.reviewer_id = None
    achievement.reviewed_at = None

# 获取团队存储目录
def _team_storage_dir(team_id, achievement_id):
    # 获取团队存储目录
    path = os.path.join(_get_storage_base_dir(), str(team_id), str(achievement_id))
    # 创建目录
    os.makedirs(path, exist_ok=True)
    # 返回团队存储目录
    return path

# 获取成果包工作目录
def _achievement_package_workspace_dir(achievement):
    # ZIP 等业务使用的成果包目录；团队解散保留展示时 achievement.team_id 可能为空。
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 如果成果包文件不为空，则返回成果包文件的目录
    if package_files:
        base_path = package_files[0].get("stored_path") or ""
        if base_path:
            return os.path.dirname(base_path)
    # 如果成果文件路径不为空，则返回成果文件的目录
    if achievement.current_file_path:
        return os.path.dirname(achievement.current_file_path)
    # 如果团队ID不为空，则返回团队存储目录
    if achievement.team_id is not None:
        return _team_storage_dir(achievement.team_id, achievement.id)

    raise BusinessError("成果文件不存在", 404)

# 教师是否可以访问团队成果
def _assert_teacher_can_access_team_achievement(user, achievement):
    if not user or user.role != "teacher":
        return
    if not achievement or not achievement.team_id:
        raise BusinessError("无权访问该成果", 403)
    if not _teacher_can_access_team(user, achievement.team_id):
        raise BusinessError("无权访问该成果", 403)


# 学生是否可以访问成果阅读
def _student_can_access_achievement_read(user_id, achievement):
    # 获取团队成员绑定
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    # 获取我的团队ID
    my_team_id = binding.team_id if binding else None
    # 如果团队ID不为空且我的团队ID不为空，则返回True
    if achievement.team_id is not None and my_team_id is not None:
        if int(achievement.team_id) == int(my_team_id):
            return True
    # 如果成果为优秀成果且公开展示，则返回True
    if achievement.is_excellent and achievement.showcase_public:
        return True
    return False

# 保存上传到成果
def _save_upload_to_achievement(user_id, file_storage):
    # 获取学生团队
    team = _get_student_team(user_id)
    # 验证上传文件
    filename = validate_upload_file(file_storage, allowed_exts=None)
    # 如果文件大小超过200MB，则抛出错误
    if file_storage.content_length and file_storage.content_length > MAX_FILE_SIZE_BYTES:
        raise BusinessError("文件过大，不能超过200MB", 400)
    # 确保成果
    achievement = _ensure_achievement(user_id, team.id)
    # 判断成果是否可修改
    _assert_can_modify_achievement(achievement)
    # 获取团队存储目录
    store_dir = _team_storage_dir(team.id, achievement.id)
    # 生成新文件名
    new_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{uuid4().hex[:8]}_{filename}"
    # 生成文件路径
    file_path = os.path.join(store_dir, new_name)
    # 保存文件
    file_storage.save(file_path)
    # 获取文件大小
    file_size = os.path.getsize(file_path)
    # 如果文件大小超过200MB，则抛出错误
    if file_size > MAX_FILE_SIZE_BYTES:
        os.remove(file_path)
        raise BusinessError("文件过大，不能超过200MB", 400)
    # 创建新版本
    _new_version(
        achievement,
        user_id,
        file_path=file_path,
        original_name=file_storage.filename,
        file_size=file_size,
        mime_type=file_storage.mimetype,
    )
    # 提交事务
    db.session.commit()
    return achievement

# 上传成果
def upload_achievement(user_id, file_storage):
    return _save_upload_to_achievement(user_id, file_storage)

# 上传成果包
def upload_achievement_package(user_id, files_map):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在
    if not binding.is_leader:
        raise BusinessError("仅队长可上传成果包", 403)
    # 确保成果
    achievement = _ensure_achievement(user_id, team.id)
    # 判断成果是否可修改
    _assert_can_modify_achievement(achievement)
    # 获取团队存储目录
    store_dir = _team_storage_dir(team.id, achievement.id)
    # 创建成果包文件列表
    package_files = []
    for key in ("document", "source", "video", "ppt"):
        file_storage = files_map.get(key)
        # 文件不存在
        if not file_storage:
            raise BusinessError(f"请上传{PACKAGE_LABELS[key]}", 400)
        # 获取文件扩展名
        ext = Path(file_storage.filename or "").suffix.lower()
        # 文件扩展名不支持
        if ext not in PACKAGE_ALLOWED_EXTS[key]:
            raise BusinessError(f"{PACKAGE_LABELS[key]}格式不支持", 400)
        # 验证上传文件
        filename = validate_upload_file(file_storage, allowed_exts=None)
        # 生成新文件名
        new_name = f"{key}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{uuid4().hex[:6]}_{filename}"
        # 生成文件路径
        file_path = os.path.join(store_dir, new_name)
        # 保存文件
        file_storage.save(file_path)
        # 获取文件大小
        file_size = os.path.getsize(file_path)
        # 如果文件大小超过200MB，则抛出错误
        if file_size > MAX_FILE_SIZE_BYTES:
            os.remove(file_path)
            raise BusinessError(f"{PACKAGE_LABELS[key]}文件过大，不能超过200MB", 400)
        # 添加成果包文件
        package_files.append(
            {
                "file_key": key,
                "label": PACKAGE_LABELS[key],
                "stored_path": file_path,
                "original_name": file_storage.filename,
                "mime_type": file_storage.mimetype or "",
                "file_size": file_size,
            }
        )
    # 创建新成果包版本
    _new_package_version(achievement, user_id, package_files)
    # 提交事务
    db.session.commit()
    return achievement

# 重新上传成果
def reupload_achievement(user_id, file_storage):
    # 获取学生团队
    team = _get_student_team(user_id)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        raise BusinessError("尚未上传成果", 404)
    # 判断成果是否可修改
    _assert_can_modify_achievement(achievement)
    # 成果状态不允许修改上传
    if achievement.status not in {"draft", "rejected", "submitted"}:
        raise BusinessError("当前状态不允许修改上传", 400)
    # 保存上传到成果
    return _save_upload_to_achievement(user_id, file_storage)

# 提交成果
def submit_achievement(user_id):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在
    if not binding.is_leader:
        raise BusinessError("仅队长可将成果正式提交给教师", 403)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        raise BusinessError("请先上传成果", 400)
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 成果文件路径为空且成果包文件为空
    if not achievement.current_file_path and not package_files:
        raise BusinessError("成果文件不存在，请重新上传", 400)
    # 成果状态不允许提交
    if achievement.status not in {"leader_received", "draft", "rejected", "submitted"}:
        raise BusinessError("当前状态不允许提交", 400)
    # 更新成果状态
    achievement.status = "submitted"
    # 更新成果提交时间
    achievement.submitted_at = datetime.utcnow()
    # 提交事务
    db.session.commit()
    return achievement

# 提交成果给队长
def submit_achievement_to_leader(user_id):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定是队长
    if binding.is_leader:
        raise BusinessError("队长请直接提交成果给教师", 400)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        raise BusinessError("请先上传成果", 400)
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 成果文件路径为空且成果包文件为空
    if not achievement.current_file_path and not package_files:
        raise BusinessError("成果文件不存在，请重新上传", 400)
    # 获取最新版本
    latest_version = (
        AchievementVersion.query.filter_by(achievement_id=achievement.id, uploaded_by=user_id)
        .order_by(AchievementVersion.version_no.desc())
        .first()
    )
    # 最新版本不存在
    if not latest_version:
        raise BusinessError("请先上传你的成果版本", 400)
    # 更新最新版本提交给队长
    latest_version.submit_to_leader = True
    # 更新最新版本审核状态
    latest_version.leader_review_status = "pending"
    # 更新最新版本审核者ID
    latest_version.leader_reviewer_id = None
    # 更新最新版本审核时间
    latest_version.leader_reviewed_at = None
    # 更新成果状态
    achievement.status = "member_submitted"
    # 提交事务
    db.session.commit()
    return achievement

# 查看队员成果提交
def list_member_achievement_submissions_for_leader(user_id):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在
    if not binding.is_leader:
        raise BusinessError("仅队长可查看队员成果提交", 403)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        return []
    # 获取最新版本
    versions = (
        AchievementVersion.query.filter_by(achievement_id=achievement.id, submit_to_leader=True)
        .order_by(AchievementVersion.version_no.desc())
        .all()
    )
    # 创建空列表
    rows = []
    # 遍历最新版本
    for version in versions:
        # 获取版本字典
        item = version.to_dict()
        # 获取上传者
        uploader = User.query.get(version.uploaded_by)
        # 更新版本字典
        item["uploader_name"] = (uploader.name or uploader.username) if uploader else ""
        # 更新版本字典
        item["uploader_student_no"] = uploader.student_no if uploader else ""
        # 添加到列表
        rows.append(item)
    # 返回列表
    return rows

# 接收队员成果
def receive_achievement_by_leader(user_id, version_id=None):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在
    if not binding.is_leader:
        raise BusinessError("仅队长可接收队员成果", 403)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        raise BusinessError("当前无可接收成果", 404)
    # 创建空版本
    target_version = None
    # 版本ID不为空，则获取版本
    if version_id:
        target_version = AchievementVersion.query.get(version_id)
        # 版本不存在或版本成果ID不等于成果ID
        if not target_version or target_version.achievement_id != achievement.id:
            raise BusinessError("队员提交版本不存在", 404)
    else:
        # 获取最新版本
        target_version = (
            AchievementVersion.query.filter_by(
                achievement_id=achievement.id, submit_to_leader=True, leader_review_status="pending"
            )
            .order_by(AchievementVersion.version_no.desc())
            .first()
        )
        # 最新版本不存在
        if not target_version:
            raise BusinessError("当前无待接收的队员成果", 400)
    # 版本未提交给队长
    if not target_version.submit_to_leader:
        raise BusinessError("该版本尚未提交给队长", 400)
    # 更新版本审核状态
    target_version.leader_review_status = "approved"
    # 更新版本审核者ID
    target_version.leader_reviewer_id = user_id
    # 更新版本审核时间
    target_version.leader_reviewed_at = datetime.utcnow()
    # 更新成果当前版本号
    achievement.current_version_no = target_version.version_no
    # 更新成果当前文件路径  
    achievement.current_file_path = target_version.file_path
    # 更新成果当前文件名
    achievement.current_original_name = target_version.original_name
    # 更新成果当前文件大小
    achievement.current_file_size = target_version.file_size
    # 更新成果当前文件类型
    achievement.current_mime_type = target_version.mime_type or ""
    # 更新成果当前成果包JSON
    achievement.current_package_json = target_version.package_json
    # 更新成果状态
    achievement.status = "leader_received"
    # 提交事务
    db.session.commit()
    return achievement

# 驳回队员成果
def reject_member_achievement_by_leader(user_id, version_id):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在
    if not binding.is_leader:
        raise BusinessError("仅队长可驳回队员成果", 403)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在
    if not achievement:
        raise BusinessError("当前无可驳回成果", 404)
    # 获取版本
    target_version = AchievementVersion.query.get(version_id)
    # 版本不存在或版本成果ID不等于成果ID
    if not target_version or target_version.achievement_id != achievement.id:
        raise BusinessError("队员提交版本不存在", 404)
    # 版本未提交给队长
    if not target_version.submit_to_leader:
        raise BusinessError("该版本尚未提交给队长", 400)
    # 更新版本审核状态
    target_version.leader_review_status = "rejected"
    # 更新版本审核者ID
    target_version.leader_reviewer_id = user_id
    # 更新版本审核时间
    target_version.leader_reviewed_at = datetime.utcnow()
    # 提交事务
    db.session.commit()
    return target_version

# 删除成果关联的磁盘文件、版本记录及团队存储目录
def _purge_achievement_files_and_versions(achievement):
    AchievementMemberScore.query.filter_by(achievement_id=achievement.id).delete(
        synchronize_session=False
    )
    # 获取成果版本
    versions = AchievementVersion.query.filter_by(achievement_id=achievement.id).all()
    # 创建空集合
    delete_paths = set()
    # 遍历成果版本
    for v in versions:
        # 成果版本文件路径不为空
        if v.file_path:
            delete_paths.add(v.file_path)
        # 遍历成果版本包文件
        for item in json.loads(v.package_json or "[]"):
            # 成果版本包文件存储路径不为空
            if item.get("stored_path"):
                delete_paths.add(item["stored_path"])
    # 成果当前文件路径不为空
    if achievement.current_file_path:
        delete_paths.add(achievement.current_file_path)
    # 遍历成果当前包文件
    for item in json.loads(achievement.current_package_json or "[]"):
        # 成果当前包文件存储路径不为空
        if item.get("stored_path"):
            delete_paths.add(item["stored_path"])
    # 遍历删除路径集合
    for path in delete_paths:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    # 删除成果版本
    AchievementVersion.query.filter_by(achievement_id=achievement.id).delete()
    # 获取成果团队ID
    tid = achievement.team_id
    # 成果团队ID不为空
    if tid is not None:
        # 获取成果团队存储目录
        store_dir = os.path.join(_get_storage_base_dir(), str(tid), str(achievement.id))
        # 成果团队存储目录存在
        if os.path.exists(store_dir):
            shutil.rmtree(store_dir, ignore_errors=True)


# 删除成果
def delete_achievement(user_id, achievement_id):
    # 获取学生团队
    team = _get_student_team(user_id)
    # 获取成果
    achievement = Achievement.query.filter_by(id=achievement_id, team_id=team.id).first()
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 判断成果是否可修改
    _assert_can_modify_achievement(achievement)
    # 成果状态不允许删除
    if achievement.status not in {"draft", "rejected"}:
        raise BusinessError("仅草稿或驳回状态可删除", 400)
    _purge_achievement_files_and_versions(achievement)
    # 删除成果
    db.session.delete(achievement)
    # 提交事务
    db.session.commit()

# 获取我的成果
def get_my_achievement(user_id):
    # 获取学生团队
    team = _get_student_team(user_id)
    # 获取成果
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    # 成果不存在，则返回空字典
    if not achievement:
        # 获取团队指标点
        inds = resolve_team_review_indicators(team.id)
        # 返回成果字典
        return {
            "achievement": None,
            "versions": [],
            "review_indicators": [_indicator_meta(i) for i in inds],
            "review_indicator_breakdown": None,
            "member_achievement_score": None,
        }
    # 获取成果版本
    versions = (
        AchievementVersion.query.filter_by(achievement_id=achievement.id)
        .order_by(AchievementVersion.version_no.desc())
        .all()
    )
    # 获取团队指标点
    inds = resolve_team_review_indicators(team.id)
    member_score = AchievementMemberScore.query.filter_by(
        achievement_id=achievement.id, user_id=user_id
    ).first()
    # 返回成果字典
    return {
        "achievement": achievement.to_dict(),
        "versions": [v.to_dict() for v in versions],
        "review_indicators": [_indicator_meta(i) for i in inds],
        "review_indicator_breakdown": build_indicator_breakdown(achievement, inds),
        "member_achievement_score": (
            _achievement_member_score_dict(achievement, member_score) if member_score else None
        ),
    }

# 获取审核成果
def list_review_achievements(reviewer_id, page=1, page_size=2):
    # 获取审核者
    reviewer = User.query.get(reviewer_id)
    # 审核者不存在或审核者角色不是教师或管理员，则抛出错误
    if not reviewer or reviewer.role not in {"teacher", "admin"}:
        raise BusinessError("无权限访问", 403)
    # 创建空列表
    rows = []
    # 获取团队
    teams = Team.query.filter(Team.review_status == "approved").all()
    # 遍历团队
    for team in teams:
        if not _teacher_can_access_team(reviewer, team.id):
            continue
        # 获取成果
        achievement = Achievement.query.filter_by(team_id=team.id).first()
        # 成果不存在，则获取团队指标点
        if not achievement:
            inds0 = resolve_team_review_indicators(team.id)
            # 添加到列表
            rows.append(
                {
                    "team_id": team.id,
                    "team_name": team.team_name,
                    "achievement": None,
                    "versions": [],
                    "review_indicators": [_indicator_meta(i) for i in inds0],
                    "review_indicator_breakdown": None,
                    "members": _team_member_items(team.id),
                    "member_scores": {},
                    "achievement_weight_percent": 100.0,
                }
            )
            continue
        # 获取成果版本
        versions = (
            AchievementVersion.query.filter_by(achievement_id=achievement.id)
            .order_by(AchievementVersion.version_no.desc())
            .all()
        )
        # 获取团队指标点
        inds = resolve_team_review_indicators(team.id)
        # 添加到列表
        rows.append(
            {
                "team_id": team.id,
                "team_name": team.team_name,
                "achievement": achievement.to_dict(),
                "versions": [v.to_dict() for v in versions],
                "review_indicators": [_indicator_meta(i) for i in inds],
                "review_indicator_breakdown": build_indicator_breakdown(achievement, inds),
                "members": _team_member_items(team.id),
                "member_scores": _achievement_member_scores_map(achievement.id),
                "achievement_weight_percent": 100.0,
            }
        )
    total = len(rows)
    start = max(page - 1, 0) * page_size
    end = start + page_size
    page_rows = rows[start:end]
    return {
        "items": page_rows,
        "data": page_rows,
        "list": page_rows,
        "rows": page_rows,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }

# 归档成果
def archive_achievement(manager_id, achievement_id, category):
    # 获取管理员
    manager = User.query.get(manager_id)
    # 管理员不存在或管理员角色不是教师或管理员
    if not manager or manager.role not in {"teacher", "admin"}:
        raise BusinessError("无权限归档", 403)
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 成果未完成审核
    if not achievement.review_completed:
        raise BusinessError("仅合格成果可归档", 400)
    # 更新成果归档分类
    achievement.archive_category = (category or "").strip() or "未分类"
    # 更新成果归档时间
    achievement.archived_at = datetime.utcnow()
    # 更新成果归档者ID
    achievement.archived_by = manager_id
    # 提交事务
    db.session.commit()
    return achievement

# 获取成果库
def list_achievement_library(user_id):
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在或用户角色不是教师或管理员
    if not user or user.role not in {"teacher", "admin"}:
        raise BusinessError("无权限访问成果库", 403)
    # 创建空列表
    rows = []
    # 获取成果
    items = (
        Achievement.query.filter(Achievement.archived_at.isnot(None))
        .order_by(Achievement.archived_at.desc())
        .all()
    )
    # 遍历成果
    for achievement in items:
        # 获取团队
        team = Team.query.get(achievement.team_id) if achievement.team_id else None
        # 获取团队显示名称
        display_name = (team.team_name if team else None) or (
            achievement.showcase_team_name_snapshot or ""
        )
        # 添加到列表
        rows.append(
            {
                "team_id": achievement.team_id,
                "team_name": display_name,
                "achievement": achievement.to_dict(),
            }
        )
    return rows


def delete_achievement_from_library(manager_id, achievement_id):
    """教师/管理员删除成果库中已归档的成果（物理文件一并清理）。"""
    manager = User.query.get(manager_id)
    if not manager or manager.role not in {"teacher", "admin"}:
        raise BusinessError("无权限删除成果库记录", 403)
    achievement = Achievement.query.get(achievement_id)
    if not achievement:
        raise BusinessError("成果不存在", 404)
    if achievement.archived_at is None:
        raise BusinessError("仅成果库中的归档成果可删除", 400)
    _purge_achievement_files_and_versions(achievement)
    db.session.delete(achievement)
    db.session.commit()


# 设置优秀成果展示
def set_achievement_showcase(manager_id, achievement_id, payload):
    # 获取教师/管理员
    manager = User.query.get(manager_id)
    # 管理员不存在或管理员角色不是教师或管理员
    if not manager or manager.role not in {"teacher", "admin"}:
        raise BusinessError("无权限设置优秀成果展示", 403)
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 成果未完成审核
    if not achievement.review_completed:
        raise BusinessError("仅合格成果可设置优秀展示", 400)
    # 设置优秀成果
    is_excellent = bool(payload.get("is_excellent"))
    # 更新成果优秀成果标识
    achievement.is_excellent = is_excellent
    # 更新成果优秀成果展示公开标识
    achievement.showcase_public = bool(payload.get("showcase_public")) if is_excellent else False
    # 更新成果优秀成果展示真实姓名标识
    achievement.showcase_realname = bool(payload.get("showcase_realname")) if is_excellent else False
    # 更新成果优秀成果展示时间
    achievement.showcase_at = datetime.utcnow() if is_excellent else None
    # 更新成果优秀成果展示者ID
    achievement.showcase_by = manager_id if is_excellent else None
    # 提交事务
    db.session.commit()
    return achievement

# 获取优秀成果展示
def list_achievement_showcase(user_id):
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在或用户角色不是教师或管理员或学生
    if not user or user.role not in {"teacher", "admin", "student"}:
        raise BusinessError("无权限访问优秀成果展示", 403)
    # 创建空列表
    rows = []
    # 获取成果
    items = (
        Achievement.query.filter_by(is_excellent=True, showcase_public=True)
        .order_by(Achievement.showcase_at.desc())
        .all()
    )
    # 遍历成果
    for achievement in items:
        # 获取团队
        team = Team.query.get(achievement.team_id) if achievement.team_id else None
        # 获取创建者
        creator = User.query.get(achievement.created_by)
        # 获取展示拥有者
        display_owner = ""
        # 成果优秀成果展示真实姓名标识且创建者存在，则设置展示拥有者
        if achievement.showcase_realname and creator:
            display_owner = creator.name or creator.username
        # 获取团队显示名称
        team_display = (
            (team.team_name if team else None)
            or (achievement.showcase_team_name_snapshot or "")
            or "已解散团队"
        )
        # 添加到列表
        rows.append(
            {
                "team_id": achievement.team_id,
                "team_name": team_display,
                "owner_name": display_owner or "匿名",
                "achievement": achievement.to_dict(),
            }
        )
    return rows

# 审核成果
def review_achievement(reviewer_id, achievement_id, payload):
    # 获取审核者
    reviewer = User.query.get(reviewer_id)
    # 审核者不存在或审核者角色不是教师或管理员
    if not reviewer or reviewer.role not in {"teacher", "admin"}:
        raise BusinessError("无权限审核", 403)
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 教师是否可以访问团队成果
    _assert_teacher_can_access_team_achievement(reviewer, achievement)
    # 已接收或已通过的成果可保存/调整审核结果
    if achievement.status not in {"teacher_received", "approved"}:
        raise BusinessError("请先接收队长提交的成果后再审核", 400)
    # 审核评论不为空，则更新成果审核评论
    if payload.get("review_comment") is not None:
        achievement.review_comment = (payload.get("review_comment") or "").strip()
    # 获取团队指标点
    indicators = (
        resolve_team_review_indicators(achievement.team_id)
        if achievement.team_id
        else []
    )
    # 获取审核完成标识
    review_completed = bool(payload.get("review_completed")) if payload.get(
        "review_completed"
    ) is not None else False
    # 成果团队评分直接使用 0-100 原始分，并挂到权重最大的一个指标点。
    if payload.get("review_score") is not None and payload.get("review_score") != "":
        achievement.review_score = _validate_score_input(payload.get("review_score"), "团队评分")
        if indicators:
            achievement.review_indicator_scores_json = json.dumps(
                {str(indicators[0].id): achievement.review_score}, ensure_ascii=False
            )
        else:
            achievement.review_indicator_scores_json = None
    elif review_completed and achievement.review_score is None:
        raise BusinessError("请填写团队评分", 400)
    member_scores = payload.get("member_scores")
    if member_scores is not None:
        if achievement.review_score is None:
            raise BusinessError("请先完成团队评分，再填写队员个人评分", 400)
        if not isinstance(member_scores, dict):
            raise BusinessError("队员个人评分格式无效", 400)
        members = _team_member_items(achievement.team_id)
        member_ids = {int(m["user_id"]) for m in members}
        normalized = {}
        for raw_uid, raw_score in member_scores.items():
            try:
                uid = int(raw_uid)
            except (TypeError, ValueError):
                raise BusinessError("队员 ID 无效", 400)
            if uid not in member_ids:
                raise BusinessError("存在不属于该团队的队员评分", 400)
            if raw_score in (None, ""):
                continue
            normalized[uid] = _validate_score_input(raw_score, "队员个人评分")
        missing = [m for m in members if int(m["user_id"]) not in normalized]
        if missing:
            names = "、".join(
                m.get("name") or m.get("student_no") or str(m["user_id"]) for m in missing
            )
            raise BusinessError(f"请为所有队员填写个人评分（缺少：{names}）", 400)
        weight_percent = 100.0
        now = datetime.utcnow()
        for uid, individual_score in normalized.items():
            row = AchievementMemberScore.query.filter_by(
                achievement_id=achievement.id, user_id=uid
            ).first()
            if not row:
                row = AchievementMemberScore(
                    achievement_id=achievement.id,
                    team_id=achievement.team_id,
                    user_id=uid,
                )
                db.session.add(row)
            row.individual_score = individual_score
            row.weight_percent = weight_percent
            row.final_score = _achievement_member_final_score(
                achievement.review_score, individual_score
            )
            row.graded_by = reviewer_id
            row.graded_at = now
    elif achievement.review_score is not None:
        weight_percent = 100.0
        now = datetime.utcnow()
        for row in AchievementMemberScore.query.filter_by(achievement_id=achievement.id).all():
            row.weight_percent = weight_percent
            row.final_score = _achievement_member_final_score(
                achievement.review_score, row.individual_score
            )
            row.graded_by = reviewer_id
            row.graded_at = now
    # 审核完成标识不为空，则更新成果审核完成标识
    if payload.get("review_completed") is not None:
        # 更新成果审核完成标识
        achievement.review_completed = review_completed
        # 审核完成标识为True，则更新成果状态为已审核
        if achievement.review_completed:
            achievement.status = "approved"
    # 更新成果审核者ID
    achievement.reviewer_id = reviewer_id
    # 更新成果审核时间
    achievement.reviewed_at = datetime.utcnow()
    # 提交事务
    db.session.commit()
    return achievement

# 驳回成果
def reject_achievement(reviewer_id, achievement_id, comment):
    # 获取审核者
    reviewer = User.query.get(reviewer_id)
    # 审核者不存在或审核者角色不是教师或管理员
    if not reviewer or reviewer.role not in {"teacher", "admin"}:
        raise BusinessError("无权限驳回", 403)
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在，则抛出错误
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 教师是否可以访问团队成果
    _assert_teacher_can_access_team_achievement(reviewer, achievement)
    # 成果状态不是已提交、教师接收或已评分通过
    if achievement.status not in {"submitted", "teacher_received", "approved"}:
        raise BusinessError("请先接收队长提交的成果后再驳回", 400)
    # 更新成果状态为已驳回
    achievement.status = "rejected"
    # 更新成果审核评论
    achievement.review_comment = (comment or "").strip()
    # 更新成果审核完成标识
    achievement.review_completed = False
    # 更新成果审核指标点得分
    achievement.review_indicator_scores_json = None
    # 更新成果审核评分
    achievement.review_score = None
    AchievementMemberScore.query.filter_by(achievement_id=achievement.id).delete()
    # 更新成果审核者ID
    achievement.reviewer_id = reviewer_id
    # 更新成果审核时间
    achievement.reviewed_at = datetime.utcnow()
    # 提交事务
    db.session.commit()
    return achievement

# 接收成果
def receive_achievement_by_teacher(reviewer_id, achievement_id):
    # 获取审核者
    reviewer = User.query.get(reviewer_id)
    # 审核者不存在或审核者角色不是教师或管理员
    if not reviewer or reviewer.role not in {"teacher", "admin"}:
        raise BusinessError("无权限接收", 403)
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 教师是否可以访问团队成果
    _assert_teacher_can_access_team_achievement(reviewer, achievement)
    # 成果状态不是已提交
    if achievement.status != "submitted":
        raise BusinessError("当前状态不可接收", 400)
    # 更新成果状态为教师接收
    achievement.status = "teacher_received"
    # 更新成果审核者ID
    achievement.reviewer_id = reviewer_id
    # 更新成果审核时间
    achievement.reviewed_at = datetime.utcnow()
    # 提交事务
    db.session.commit()
    return achievement

# 获取成果下载
def get_achievement_download(user_id, achievement_id):
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果文件不存在", 404)
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在
    if not user:
        raise BusinessError("用户不存在", 404)
    # 用户角色是学生且无权访问成果
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权下载该成果", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 成果包文件不为空，则创建成果包文件
    if package_files:
        # 获取成果包工作空间目录
        package_dir = _achievement_package_workspace_dir(achievement)
        # 创建成果包文件
        zip_path = os.path.join(package_dir, "achievement_package.zip")
        # 创建成果包文件
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in package_files:
                file_path = item.get("stored_path")
                original_name = item.get("original_name") or os.path.basename(file_path or "")
                if file_path and os.path.exists(file_path):
                    zf.write(file_path, arcname=original_name)
        # 返回成果包文件路径和文件名
        return zip_path, "成果包.zip"
    # 成果文件不存在
    if not achievement.current_file_path:
        raise BusinessError("成果文件不存在", 404)
    return achievement.current_file_path, achievement.current_original_name or "achievement_file"

# 获取成果版本下载
def get_achievement_version_download(user_id, version_id):
    # 获取成果版本
    version = AchievementVersion.query.get(version_id)
    # 成果版本不存在或成果版本文件路径不存在
    if not version or not version.file_path:
        raise BusinessError("成果版本不存在", 404)
    # 获取成果
    achievement = Achievement.query.get(version.achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在
    if not user:
        raise BusinessError("用户不存在", 404)
    # 用户角色是学生且无权访问成果
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权下载该成果版本", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件
    package_files = json.loads(version.package_json or "[]")
    # 成果包文件不为空，则返回成果包文件路径和文件名
    if package_files:
        source_file = next((item for item in package_files if item.get("file_key") == "source"), package_files[0])
        return source_file.get("stored_path"), source_file.get("original_name") or "achievement_version_file"
    return version.file_path, version.original_name or "achievement_version_file"

# 删除成果版本
def delete_achievement_version(user_id, version_id):
    # 获取团队成员绑定
    team, binding = _get_team_member_binding(user_id)
    # 团队成员绑定不存在或团队成员绑定不是队长
    if not binding.is_leader:
        raise BusinessError("仅队长可删除历史版本", 403)
    # 获取成果版本
    version = AchievementVersion.query.get(version_id)
    # 成果版本不存在
    if not version:
        raise BusinessError("成果版本不存在", 404)
    # 获取成果
    achievement = Achievement.query.get(version.achievement_id)
    # 成果不存在或成果团队ID不等于团队ID
    if not achievement or achievement.team_id != team.id:
        raise BusinessError("无权删除该版本", 403)
    # 判断成果是否可修改
    _assert_can_modify_achievement(achievement)
    # 成果版本号等于当前成果版本号
    if int(version.version_no or 0) == int(achievement.current_version_no or 0):
        raise BusinessError("当前版本不可删除，仅支持删除历史版本", 400)
    # 创建空集合
    delete_paths = set()
    # 成果版本文件路径不为空，则添加到集合
    if version.file_path:
        delete_paths.add(version.file_path)
    # 获取成果包文件
    package_files = json.loads(version.package_json or "[]")
    # 遍历成果包文件
    for item in package_files:
        if item.get("stored_path"):
            delete_paths.add(item["stored_path"])
    # 遍历删除路径
    for path in delete_paths:
        # 删除路径存在，则删除
        if path and os.path.exists(path):
            try:
                # 删除文件
                os.remove(path)
            except OSError:
                # 如果删除失败，则忽略
                pass
    # 删除成果版本
    db.session.delete(version)
    # 提交事务
    db.session.commit()
    return version

# 获取成果包文件下载
def get_achievement_package_file_download(user_id, achievement_id, file_key):
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在
    if not user:
        raise BusinessError("用户不存在", 404)
    # 用户角色是学生且无权访问成果
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权下载该成果", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 获取成果包文件
    item = next((f for f in package_files if f.get("file_key") == file_key), None)
    # 成果包文件不存在
    if not item:
        raise BusinessError("成果包文件不存在", 404)
    return item.get("stored_path"), item.get("original_name") or "achievement_file"

# 获取成果包文件预览
def get_achievement_package_file_preview(user_id, achievement_id, file_key):
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在
    if not user:
        raise BusinessError("用户不存在", 404)
    # 用户角色是学生且无权访问成果
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权预览该成果", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件
    package_files = json.loads(achievement.current_package_json or "[]")
    # 获取成果包文件
    item = next((f for f in package_files if f.get("file_key") == file_key), None)
    # 成果包文件不存在
    if not item:
        raise BusinessError("成果包文件不存在", 404)
    # 获取成果包文件路径
    file_path = item.get("stored_path")
    # 获取成果包文件名称
    original_name = item.get("original_name")
    # 获取成果包文件扩展名
    ext = Path(original_name or "").suffix.lower()
    # 成果包文件扩展名在预览内联扩展名中，则返回成果包文件路径和文件名
    if ext in PREVIEW_INLINE_EXTS or ext in {".doc", ".docx", ".ppt", ".pptx", ".mp4"}:
        return {"mode": "file", "file_path": file_path, "download_name": original_name, "as_attachment": False}
    # 成果包文件扩展名在预览文本扩展名中，则返回成果包文件内容
    if ext in PREVIEW_TEXT_EXTS:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(20000)
        return {"mode": "text", "content": content}
    raise BusinessError("当前文件类型不支持在线预览，请下载查看", 400)


def run_achievement_document_check(user_id, achievement_id):
    achievement = Achievement.query.get(achievement_id)
    if not achievement:
        raise BusinessError("成果不存在", 404)
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权查重该成果", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    if user.role not in {"teacher", "admin", "student"}:
        raise BusinessError("无权查重该成果", 403)
    package_files = json.loads(achievement.current_package_json or "[]")
    item = next((f for f in package_files if f.get("file_key") == "document"), None)
    if not item:
        raise BusinessError("成果包文档不存在", 404)
    from app.services.doc_check_service import run_doc_check_existing_file

    return run_doc_check_existing_file(
        user_id,
        item.get("stored_path"),
        item.get("original_name") or "achievement_document",
        item.get("mime_type") or "",
    )

# 获取成果版本预览
def get_achievement_version_preview(user_id, version_id):
    # 获取成果版本
    version = AchievementVersion.query.get(version_id)
    # 成果版本不存在或成果版本文件路径不存在
    if not version or not version.file_path:
        raise BusinessError("成果版本不存在", 404)
    # 获取成果
    achievement = Achievement.query.get(version.achievement_id)
    # 成果不存在
    if not achievement:
        raise BusinessError("成果不存在", 404)
    # 获取用户
    user = User.query.get(user_id)
    # 用户不存在
    if not user:
        raise BusinessError("用户不存在", 404)
    # 用户角色是学生且无权访问成果
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权预览该成果版本", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件扩展名
    ext = Path(version.original_name or "").suffix.lower()
    # 成果包文件扩展名在预览内联扩展名中，则返回成果包文件路径和文件名
    if ext in PREVIEW_INLINE_EXTS:
        return {
            "mode": "file",
            "file_path": version.file_path,
            "download_name": version.original_name or "preview_file",
            "as_attachment": False,
        }
    # 成果包文件扩展名在预览文本扩展名中，则返回成果包文件内容
    if ext in PREVIEW_TEXT_EXTS:
        with open(version.file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(20000)
        return {"mode": "text", "content": content}
    raise BusinessError("当前文件类型不支持在线预览，请下载查看", 400)

# 获取成果预览
def get_achievement_preview(user_id, achievement_id):
    # 获取成果
    achievement = Achievement.query.get(achievement_id)
    # 成果不存在或成果文件路径不存在
    if not achievement or not achievement.current_file_path:
        raise BusinessError("成果文件不存在", 404)
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    if user.role == "student" and not _student_can_access_achievement_read(user_id, achievement):
        raise BusinessError("无权预览该成果", 403)
    if user.role == "teacher":
        _assert_teacher_can_access_team_achievement(user, achievement)
    # 获取成果包文件扩展名
    ext = Path(achievement.current_original_name or "").suffix.lower()
    # 成果包文件扩展名在预览内联扩展名中，则返回成果包文件路径和文件名
    if ext in PREVIEW_INLINE_EXTS:
        return {
            "mode": "file",
            "file_path": achievement.current_file_path,
            "download_name": achievement.current_original_name or "preview_file",
            "as_attachment": False,
        }
    # 成果包文件扩展名在预览文本扩展名中，则返回成果包文件内容
    if ext in PREVIEW_TEXT_EXTS:
        with open(achievement.current_file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(20000)
        return {"mode": "text", "content": content}
    raise BusinessError("当前文件类型不支持在线预览，请下载查看", 400)


