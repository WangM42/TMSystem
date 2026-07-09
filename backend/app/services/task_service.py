"""任务：阶段任务、任务提交、团队成员任务等业务逻辑。"""
import json
import math
from datetime import datetime
from pathlib import Path

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.task import (
    StageTask,
    TaskMemberScore,
    TaskSubmission,
    TeamMemberTask,
    _task_submission_indicator_scores_dict,
)
from app.models.team import Team, TeamMember
from app.models.topic import CourseOutline, IndicatorPoint, Topic, TopicSelection
from app.models.user import User


DEFAULT_STAGE_TASK_SCORE = 100.0


def _parse_task_score(raw):
    """任务满分，未传时默认 100。"""
    if raw is None or raw == "":
        return DEFAULT_STAGE_TASK_SCORE
    return float(raw)


def _parse_bool_flag(raw, default=False):
    if raw is None:
        return default
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return raw != 0
    if isinstance(raw, str):
        return raw.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(raw)


def _validate_review_score_value(raw, field_name):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise BusinessError(f"{field_name}须为数字", 400)
    if math.isnan(value) or math.isinf(value) or value < 0 or value > 100:
        raise BusinessError(f"{field_name}须在 0-100 之间", 400)
    return value


def _task_member_final_score(team_score, individual_score):
    value = float(team_score) * 0.5 + float(individual_score) * 0.5
    return round(max(0.0, min(100.0, value)), 2)


def _team_member_items(team_id):
    bindings = TeamMember.query.filter_by(team_id=team_id).all()
    rows = []
    for binding in bindings:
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


def _task_member_scores_map(submission_id):
    rows = TaskMemberScore.query.filter_by(submission_id=submission_id).all()
    return {str(row.user_id): row.to_dict() for row in rows}


def _indicator_ids_from_payload(payload):
    """从 indicator_id / indicator_ids 解析指标点 ID 列表（最多一个）。"""
    if payload is None:
        return []
    if isinstance(payload, dict):
        if "indicator_id" in payload:
            raw = payload.get("indicator_id")
            return [] if raw in (None, "") else [raw]
        ids = payload.get("indicator_ids")
        if ids is not None:
            return list(ids) if isinstance(ids, (list, tuple)) else [ids]
        return []
    if isinstance(payload, (list, tuple)):
        return list(payload)
    return [payload]


def _apply_stage_task_outline_indicators(task, outline_id, indicator_ids):
    """可选关联课程大纲；若选了指标点则必须选大纲，且指标点须属于该大纲（最多一个）。"""
    ids = _indicator_ids_from_payload(indicator_ids)
    if len(ids) > 1:
        raise BusinessError("每个阶段任务最多关联一个指标点", 400)
    if ids and (outline_id in (None, "")):
        raise BusinessError("关联指标点前请先选择课程大纲", 400)
    if outline_id in (None, ""):
        task.outline_id = None
        task.indicators = []
        return
    outline = CourseOutline.query.get(int(outline_id))
    if not outline:
        raise BusinessError("课程大纲不存在", 404)
    task.outline_id = outline.id
    if not ids:
        task.indicators = []
        return
    try:
        id_set = {int(x) for x in ids}
    except (TypeError, ValueError):
        raise BusinessError("指标点 ID 无效", 400)
    inds = IndicatorPoint.query.filter(IndicatorPoint.id.in_(id_set)).all()
    if len(inds) != len(id_set):
        raise BusinessError("存在无效的指标点", 400)
    for i in inds:
        if i.outline_id != outline.id:
            raise BusinessError("所选指标点须属于该课程大纲", 400)
    task.indicators = inds


def _team_topic_outline_id(team_id):
    """团队当前选题（待审核/已通过）对应课题的课程大纲 ID；无则 None。"""
    selection = (
        TopicSelection.query.filter_by(team_id=team_id)
        .filter(TopicSelection.status.in_(["approved", "pending"]))
        .order_by(TopicSelection.id.desc())
        .first()
    )
    if not selection or not selection.topic_id:
        return None
    topic = Topic.query.get(selection.topic_id)
    if not topic or not topic.outline_id:
        return None
    return int(topic.outline_id)


# 判断任务是否可见
def _task_visible_to_student(task, student, team_topic_outline_id=None):
    # 获取教师
    teacher = User.query.get(task.teacher_id) if task.teacher_id else None
    # 教师不存在
    if not teacher:
        return False
    # 管理员不再作为阶段任务发布者；历史数据亦不对学生展示
    if teacher.role == "admin":
        return False
    elif teacher.role == "teacher":
        if not teacher.class_id or not student.class_id:
            return False
        if teacher.class_id != student.class_id:
            return False
    else:
        return False
    # 须与团队选题课题所属课程（大纲）一致
    if team_topic_outline_id is None:
        return False
    if task.outline_id is None or int(task.outline_id) != int(team_topic_outline_id):
        return False
    return True

# 创建阶段任务
def create_stage_task(teacher_id, payload):
    # 获取教师
    user = User.query.get(teacher_id)
    # 教师不存在
    if not user or user.role != "teacher":
        raise BusinessError("仅教师可创建任务", 403)
    title = (payload.get("title") or "").strip()
    if not title:
        raise BusinessError("任务标题不能为空", 400)
    deadline = payload.get("deadline")
    if not deadline:
        raise BusinessError("请设置截止时间", 400)
    # 创建阶段任务
    task = StageTask(
        title=title,
        description=(payload.get("description") or "").strip(),
        deadline=datetime.fromisoformat(deadline),
        score=_parse_task_score(payload.get("score")),
        allow_withdraw=_parse_bool_flag(payload.get("allow_withdraw"), True),
        teacher_id=teacher_id,
    )
    _apply_stage_task_outline_indicators(task, payload.get("outline_id"), payload)
    # 添加阶段任务到数据库
    db.session.add(task)
    # 提交事务
    db.session.commit()
    return task

# 获取阶段任务
def list_stage_tasks(user_id=None, outline_id=None):
    # 获取阶段任务查询
    query = StageTask.query
    # 用户ID不为空，则过滤阶段任务
    if user_id is not None:
        user = User.query.get(user_id)
        if user and user.role == "teacher":
            query = query.filter(StageTask.teacher_id == user.id)
    if outline_id is not None:
        query = query.filter(StageTask.outline_id == int(outline_id))
    user = User.query.get(user_id) if user_id is not None else None
    rows = []
    for task in query.order_by(StageTask.created_at.asc(), StageTask.id.asc()).all():
        item = task.to_dict()
        if user and user.role == "teacher":
            item.update(_task_submission_summary_for_teacher(user, task))
        rows.append(item)
    return rows


def _task_submission_summary_for_teacher(operator, task):
    total = 0
    submitted = 0
    teams = Team.query.filter(Team.review_status == "approved").all()
    for team in teams:
        class_ids = {
            member.user.class_id
            for member in TeamMember.query.filter_by(team_id=team.id).all()
            if member.user and member.user.class_id is not None
        }
        if not operator.class_id or class_ids != {operator.class_id}:
            continue
        if task.outline_id is not None:
            team_oid = _team_topic_outline_id(team.id)
            if team_oid is None or int(team_oid) != int(task.outline_id):
                continue
        total += 1
        submission = TaskSubmission.query.filter_by(task_id=task.id, team_id=team.id).first()
        if submission and submission.status == "completed":
            submitted += 1
    rate = round(submitted * 100.0 / total, 2) if total else 0.0
    return {
        "expected_team_count": total,
        "submitted_team_count": submitted,
        "submission_rate": rate,
    }


def _team_in_teacher_class(team, operator):
    class_ids = {
        member.user.class_id
        for member in TeamMember.query.filter_by(team_id=team.id).all()
        if member.user and member.user.class_id is not None
    }
    return bool(operator.class_id and class_ids == {operator.class_id})


def _task_applies_to_team(task, team):
    if task.outline_id is None:
        return False
    team_oid = _team_topic_outline_id(team.id)
    if team_oid is None or int(team_oid) != int(task.outline_id):
        return False
    return True


def get_team_task_panel(operator_id, team_id, outline_id=None):
    operator = User.query.get(operator_id)
    if not operator or operator.role != "teacher":
        raise BusinessError("无权限查看小组任务面板", 403)
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if team.review_status != "approved":
        raise BusinessError("仅可查看已通过审核的团队", 400)
    if not _team_in_teacher_class(team, operator):
        raise BusinessError("仅可查看本班团队", 403)

    query = StageTask.query.filter_by(teacher_id=operator.id)
    if outline_id is not None:
        query = query.filter(StageTask.outline_id == int(outline_id))
    tasks = query.order_by(StageTask.created_at.asc(), StageTask.id.asc()).all()

    task_rows = []
    completed = 0
    applicable = 0
    for task in tasks:
        applies = _task_applies_to_team(task, team)
        submission = (
            TaskSubmission.query.filter_by(task_id=task.id, team_id=team.id).first()
            if applies
            else None
        )
        is_completed = bool(submission and submission.status == "completed")
        if applies:
            applicable += 1
            if is_completed:
                completed += 1
        task_rows.append(
            {
                "task_id": task.id,
                "title": task.title,
                "applicable": applies,
                "completed": is_completed,
                "status": (
                    submission.status
                    if submission
                    else ("na" if not applies else "pending")
                ),
            }
        )
    total = applicable
    return {
        "team_id": team.id,
        "team_name": team.team_name,
        "total_task_count": total,
        "completed_task_count": completed,
        "completion_rate": round(completed * 100.0 / total, 2) if total else 0.0,
        "tasks": task_rows,
    }


# 更新阶段任务
def update_stage_task(operator_id, task_id, payload):
    # 获取阶段任务
    task = StageTask.query.get(task_id)
    # 阶段任务不存在
    if not task:
        raise BusinessError("任务不存在", 404)
    # 获取操作员
    operator = User.query.get(operator_id)
    if not operator:
        raise BusinessError("用户不存在", 404)
    if task.teacher_id != operator_id:
        raise BusinessError("无权修改该任务", 403)
    # 清理标题
    if payload.get("title") is not None:
        title = payload.get("title", "").strip()
        if not title:
            raise BusinessError("任务标题不能为空", 400)
        task.title = title
    # 清理描述
    if payload.get("description") is not None:
        task.description = (payload.get("description") or "").strip()
    # 清理截止时间
    if payload.get("deadline") is not None:
        deadline = payload.get("deadline")
        if not deadline:
            raise BusinessError("请设置截止时间", 400)
        task.deadline = datetime.fromisoformat(deadline)
    # 清理分数
    if payload.get("score") is not None:
        task.score = _parse_task_score(payload.get("score"))
    if payload.get("allow_withdraw") is not None:
        task.allow_withdraw = _parse_bool_flag(payload.get("allow_withdraw"), True)
    # 清理课程大纲ID和指标点ID
    if "outline_id" in payload or "indicator_ids" in payload or "indicator_id" in payload:
        if "outline_id" in payload:
            raw_oid = payload.get("outline_id")
            oid = int(raw_oid) if raw_oid not in (None, "") else None
        else:
            oid = task.outline_id
        if "indicator_ids" in payload or "indicator_id" in payload:
            iids = _indicator_ids_from_payload(payload)
        elif "outline_id" in payload and oid != task.outline_id:
            iids = []
        else:
            iids = [i.id for i in (task.indicators or [])]
        _apply_stage_task_outline_indicators(task, oid, iids)
    # 提交事务
    db.session.commit()
    return task

# 删除阶段任务
def delete_stage_task(operator_id, task_id):
    # 获取阶段任务
    task = StageTask.query.get(task_id)
    # 阶段任务不存在
    if not task:
        raise BusinessError("任务不存在", 404)
    # 获取操作员
    operator = User.query.get(operator_id)
    # 操作员不存在
    if not operator:
        raise BusinessError("用户不存在", 404)
    # 操作员不是教师或管理员
    if task.teacher_id != operator_id:
        raise BusinessError("无权删除该任务", 403)
    # 删除任务提交
    TaskMemberScore.query.filter_by(task_id=task_id).delete()
    TaskSubmission.query.filter_by(task_id=task_id).delete()
    # 删除阶段任务
    db.session.delete(task)
    # 提交事务
    db.session.commit()

def _stage_task_deadline_passed(task):
    """截止时间已过（与列表中 is_overdue 一致，均使用 naive UTC）。"""
    return bool(task and task.deadline and datetime.utcnow() > task.deadline)

# 获取阶段任务排序后的指标点
def _stage_task_sorted_indicators(task):
    if not task:
        return []
    return sorted(task.indicators or [], key=lambda x: (x.sort_order, x.id))

def _collect_indicator_score_values(indicators, scores_by_id):
    """读取各指标点得分（0–100），不按指标点权重加权。"""
    if not indicators:
        return []
    values = []
    for ind in indicators:
        key = str(ind.id)
        raw = scores_by_id.get(key)
        if raw is None:
            raw = scores_by_id.get(ind.id)
        if raw is None:
            raise BusinessError(f"缺少指标点「{ind.name or ind.indicator_no or ind.id}」得分", 400)
        try:
            val = float(raw)
        except (TypeError, ValueError):
            raise BusinessError(f"指标点「{ind.name or ind.id}」得分无效", 400)
        if math.isnan(val) or math.isinf(val) or val < 0 or val > 100:
            raise BusinessError(f"指标点「{ind.name or key}」评分须在 0-100 之间", 400)
        values.append(val)
    return values


def _task_review_score_from_indicators(indicators, scores_by_id):
    """任务审核分：关联指标点得分的算术平均，不使用指标点权重。"""
    values = _collect_indicator_score_values(indicators, scores_by_id)
    if not values:
        return None
    avg = sum(values) / float(len(values))
    return round(min(100.0, max(0.0, avg)), 2)


# 获取学生团队
def _get_student_team(user_id):
    # 获取用户团队绑定
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    # 用户团队绑定不存在
    if not binding:
        raise BusinessError("请先加入团队", 400)
    # 获取团队
    return Team.query.get(binding.team_id)

# 获取学生任务
def list_tasks_for_student(user_id):
    # 获取学生
    student = User.query.get(user_id)
    # 学生不存在或学生不是学生
    if not student or student.role != "student":
        raise BusinessError("仅学生可查看任务", 403)
    # 获取学生团队
    team = _get_student_team(user_id)
    team_outline_id = _team_topic_outline_id(team.id)
    # 获取阶段任务
    tasks = StageTask.query.order_by(StageTask.id.desc()).all()
    # 创建结果列表
    result = []
    # 遍历阶段任务
    for t in tasks:
        # 阶段任务不可见，则跳过
        if not _task_visible_to_student(t, student, team_outline_id):
            continue
        # 获取阶段任务字典
        item = t.to_dict()
        # 获取任务提交
        submission = TaskSubmission.query.filter_by(task_id=t.id, team_id=team.id).first()
        # 任务提交存在，则设置任务状态和任务提交
        if submission:
            item["task_status"] = submission.status
            item["submission"] = submission.to_dict()
            member_score = TaskMemberScore.query.filter_by(
                submission_id=submission.id, user_id=user_id
            ).first()
            item["submission"]["member_task_score"] = (
                member_score.to_dict() if member_score else None
            )
        # 任务提交不存在，则设置任务状态和任务提交为空
        else:
            item["task_status"] = "pending"
            item["submission"] = None
        # 已过截止时间（无论是否已提交；前端据此禁止学生提交/收回等操作）
        item["is_overdue"] = _stage_task_deadline_passed(t)
        # 添加结果
        result.append(item)
    return result

# 提交任务
def submit_task(user_id, task_id, content="", file_paths=None):
    # 获取学生
    student = User.query.get(user_id)
    # 学生不存在或学生不是学生
    if not student or student.role != "student":
        raise BusinessError("仅学生可提交任务", 403)
    # 获取学生团队
    team = _get_student_team(user_id)
    team_outline_id = _team_topic_outline_id(team.id)
    # 获取阶段任务
    task = StageTask.query.get(task_id)
    # 阶段任务不存在
    if not task:
        raise BusinessError("任务不存在", 404)
    # 阶段任务不可见
    if not _task_visible_to_student(task, student, team_outline_id):
        raise BusinessError("无权提交该任务", 403)
    if _stage_task_deadline_passed(task):
        raise BusinessError("任务已截止，无法提交或修改", 403)
    # 获取文件路径
    files = file_paths or []
    # 获取任务提交
    submission = TaskSubmission.query.filter_by(task_id=task_id, team_id=team.id).first()
    # 任务提交存在且任务状态为已完成
    if submission and submission.status == "completed":
        raise BusinessError("已提交，不能重复上传，请先撤回后再提交", 400)
    # 任务提交不存在，则创建任务提交
    if not submission:
        # 创建任务提交
        submission = TaskSubmission(task_id=task_id, team_id=team.id, submitted_by=user_id)
        db.session.add(submission)
        db.session.flush()
    elif submission.id:
        TaskMemberScore.query.filter_by(submission_id=submission.id).delete()
    submission.content = content
    submission.files_json = json.dumps(files, ensure_ascii=False)
    submission.status = "completed"
    submission.feedback = ""
    submission.review_score = None
    submission.review_indicator_scores_json = None
    submission.feedback_completed = False
    submission.reviewer_id = None
    submission.reviewed_at = None
    submission.submitted_by = user_id
    submission.submitted_at = datetime.utcnow()
    db.session.commit()
    return submission

# 收回任务
def withdraw_submission(user_id, task_id):
    # 获取学生团队
    student = User.query.get(user_id)
    team = _get_student_team(user_id)
    team_outline_id = _team_topic_outline_id(team.id)
    task = StageTask.query.get(task_id)
    if not task:
        raise BusinessError("任务不存在", 404)
    if not student or student.role != "student":
        raise BusinessError("仅学生可操作", 403)
    if not _task_visible_to_student(task, student, team_outline_id):
        raise BusinessError("无权撤回该任务", 403)
    if _stage_task_deadline_passed(task):
        raise BusinessError("任务已截止，无法撤回", 403)
    if not task.allow_withdraw:
        raise BusinessError("教师已设置该任务不可撤回", 403)
    # 获取任务提交
    submission = TaskSubmission.query.filter_by(task_id=task_id, team_id=team.id).first()
    # 任务提交不存在
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    # 任务提交状态不为已完成
    if submission.status != "completed":
        raise BusinessError("当前状态不可撤回", 400)
    submission.status = "withdrawn"
    TaskMemberScore.query.filter_by(submission_id=submission.id).delete()
    submission.reviewer_id = None
    submission.reviewed_at = None
    db.session.commit()
    return submission

# 获取逾期提醒
def overdue_reminders(operator_id=None):
    # 获取操作员
    operator = User.query.get(operator_id) if operator_id is not None else None
    # 操作员不存在或操作员不是教师或管理员
    if operator_id is not None and (not operator or operator.role != "teacher"):
        raise BusinessError("无权限查看逾期提醒", 403)
    # 创建提醒列表
    reminders = []
    now = datetime.utcnow()
    tasks = StageTask.query.all()
    # 遍历阶段任务
    for task in tasks:
        if operator and operator.role == "teacher" and task.teacher_id != operator.id:
            continue
        # 获取团队
        teams = Team.query.filter(Team.review_status == "approved").all()
        # 遍历团队
        for team in teams:
            # 操作员是教师且阶段任务教师ID不等于操作员ID，则跳过
            if operator and operator.role == "teacher":
                # 获取班级ID列表
                class_ids = {
                    member.user.class_id
                    for member in TeamMember.query.filter_by(team_id=team.id).all()
                    if member.user and member.user.class_id is not None
                }
                # 操作员班级ID为空或班级ID列表不等于操作员班级ID列表，则跳过
                if not operator.class_id or class_ids != {operator.class_id}:
                    continue
            # 获取任务提交
            submitted = TaskSubmission.query.filter_by(task_id=task.id, team_id=team.id).first()
            # 任务提交不存在且当前时间大于截止时间，则添加提醒
            if not submitted and now > task.deadline:
                # 添加提醒
                reminders.append(
                    {
                        "task_id": task.id,
                        "task_title": task.title,
                        "team_id": team.id,
                        "team_name": team.team_name,
                        "deadline": task.deadline.isoformat(),
                        "message": f"团队 {team.team_name} 任务逾期未提交",
                    }
                )
    return reminders

# 解析文件
def _parse_files(files_json):
    try:
        return json.loads(files_json or "[]")
    except Exception:
        return []

# 标准化文件项
def _normalize_file_item(item):
    # item是字典，则获取存储路径和原始文件名
    if isinstance(item, dict):
        stored_path = item.get("stored_path") or item.get("path") or ""
        original_name = item.get("original_name") or Path(stored_path).name
        return {"stored_path": stored_path, "original_name": original_name}
    # item是字符串，则获取存储路径和原始文件名
    if isinstance(item, str):
        # 获取存储路径和原始文件名
        return {"stored_path": item, "original_name": Path(item).name}
    return {"stored_path": "", "original_name": "file"}

# 获取任务进度
def get_task_progress(operator_id, task_id):
    # 获取阶段任务
    task = StageTask.query.get(task_id)
    # 阶段任务不存在
    if not task:
        raise BusinessError("任务不存在", 404)
    # 获取操作员
    operator = User.query.get(operator_id)
    # 操作员不存在或操作员不是教师或管理员
    if not operator or operator.role != "teacher":
        raise BusinessError("无权限查看提交情况", 403)
    # 操作员是教师且阶段任务教师ID不等于操作员ID
    if operator.role == "teacher" and task.teacher_id != operator.id:
        raise BusinessError("仅可查看自己发布任务的提交情况", 403)

    # 获取团队
    teams = Team.query.filter(Team.review_status == "approved").all()
    # 创建结果列表
    rows = []
    # 遍历团队
    for team in teams:
        # 操作员是教师且阶段任务教师ID不等于操作员ID，则跳过
        if operator.role == "teacher":
            class_ids = {
                member.user.class_id
                for member in TeamMember.query.filter_by(team_id=team.id).all()
                if member.user and member.user.class_id is not None
            }
            # 操作员班级ID为空或班级ID列表不等于操作员班级ID列表，则跳过
            if not operator.class_id or class_ids != {operator.class_id}:
                continue
        # 任务关联了课程大纲时，仅展示选题课题属于该课程的团队
        if task.outline_id is not None:
            team_oid = _team_topic_outline_id(team.id)
            if team_oid is None or int(team_oid) != int(task.outline_id):
                continue
        # 获取任务提交
        submission = TaskSubmission.query.filter_by(task_id=task_id, team_id=team.id).first()
        members = _team_member_items(team.id)
        # 任务提交存在，则获取文件并添加结果
        if submission:
            # 获取文件
            files = _parse_files(submission.files_json)
            # 添加结果
            rows.append(
                {
                    "team_id": team.id,
                    "team_name": team.team_name,
                    "status": submission.status or "completed",
                    "submission_id": submission.id,
                    "submitted_at": submission.submitted_at.isoformat(),
                    "submitted_by": submission.submitted_by,
                    "content": submission.content or "",
                    "feedback": submission.feedback or "",
                    "review_score": submission.review_score,
                    "review_indicator_scores": _task_submission_indicator_scores_dict(submission),
                    "members": members,
                    "member_scores": _task_member_scores_map(submission.id),
                    "feedback_completed": bool(submission.feedback_completed),
                    "files": [
                        {
                            "index": idx,
                            "name": _normalize_file_item(file_item)["original_name"],
                        }
                        for idx, file_item in enumerate(files)
                    ],
                }
            )
        else:
            # 添加结果
            rows.append(
                {
                    "team_id": team.id,
                    "team_name": team.team_name,
                    "status": "pending",
                    "submission_id": None,
                    "submitted_at": "",
                    "submitted_by": None,
                    "content": "",
                    "feedback": "",
                    "review_score": None,
                    "review_indicator_scores": {},
                    "members": members,
                    "member_scores": {},
                    "feedback_completed": False,
                    "files": [],
                }
            )
    # 获取阶段任务排序后的指标点
    inds = _stage_task_sorted_indicators(task)
    # 获取阶段任务排序后的指标点权重
    task_indicators = [
        {"id": i.id, "name": i.name or i.indicator_no or str(i.id), "weight": float(i.weight or 0)}
        for i in inds
    ]
    # 返回结果
    return {"rows": rows, "task_indicators": task_indicators}

# 获取提交文件路径
def get_submission_file_path(submission_id, file_index):
    # 获取任务提交
    submission = TaskSubmission.query.get(submission_id)
    # 任务提交不存在
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    # 获取文件
    files = _parse_files(submission.files_json)
    # 文件索引小于0或文件索引大于文件列表长度
    if file_index < 0 or file_index >= len(files):
        raise BusinessError("附件不存在", 404)
    # 标准化文件项
    normalized = _normalize_file_item(files[file_index])
    # 存储路径为空
    if not normalized["stored_path"]:
        raise BusinessError("附件路径无效", 400)
    # 返回存储路径和原始文件名
    return normalized["stored_path"], normalized["original_name"]


def run_task_submission_file_check(operator_id, submission_id, file_index):
    operator = User.query.get(operator_id)
    if not operator or operator.role != "teacher":
        raise BusinessError("无权限查重任务提交", 403)
    submission = TaskSubmission.query.get(submission_id)
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    task = StageTask.query.get(submission.task_id)
    if not task:
        raise BusinessError("任务不存在", 404)
    if task.teacher_id != operator.id:
        raise BusinessError("仅可查重自己发布任务的提交", 403)
    files = _parse_files(submission.files_json)
    if file_index < 0 or file_index >= len(files):
        raise BusinessError("附件不存在", 404)
    normalized = _normalize_file_item(files[file_index])
    from app.services.doc_check_service import run_doc_check_existing_file

    return run_doc_check_existing_file(
        operator_id,
        normalized["stored_path"],
        normalized["original_name"],
    )

# 回复提交
def reply_submission(
    reviewer_id,
    submission_id,
    feedback,
    review_score=None,
    feedback_completed=None,
    review_indicator_scores=None,
    member_scores=None,
):
    reviewer = User.query.get(reviewer_id)
    if not reviewer or reviewer.role != "teacher":
        raise BusinessError("无权限回复", 403)
    submission = TaskSubmission.query.get(submission_id)
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    submission.feedback = (feedback or "").strip()
    # 获取阶段任务
    task = StageTask.query.get(submission.task_id)
    # 获取阶段任务排序后的指标点
    inds = _stage_task_sorted_indicators(task)
    # 是否存在指标点得分
    has_indicator_scores = isinstance(review_indicator_scores, dict) and len(review_indicator_scores) > 0
    # 是否存在平分得分
    has_flat_score = review_score is not None and review_score != ""
    # 是否存在指标点得分或平分得分
    if has_indicator_scores or has_flat_score:
        if len(inds) >= 1:
            if has_indicator_scores:
                id_set = {i.id for i in inds}
                normalized = {}
                for k, v in review_indicator_scores.items():
                    try:
                        kid = int(k)
                    except (TypeError, ValueError):
                        raise BusinessError("指标点 ID 无效", 400)
                    if kid not in id_set:
                        raise BusinessError("存在不属于本任务的指标点得分", 400)
                    normalized[str(kid)] = float(v)
                for i in inds:
                    if str(i.id) not in normalized:
                        raise BusinessError(f"请为关联指标点打分（缺少：{i.name or i.id}）", 400)
                submission.review_indicator_scores_json = json.dumps(
                    normalized, ensure_ascii=False
                )
                submission.review_score = _task_review_score_from_indicators(inds, normalized)
            elif has_flat_score:
                v = float(review_score)
                if math.isnan(v) or math.isinf(v) or v < 0 or v > 100:
                    raise BusinessError("评分须在 0-100 之间", 400)
                submission.review_score = v
                if len(inds) == 1:
                    submission.review_indicator_scores_json = json.dumps(
                        {str(inds[0].id): v}, ensure_ascii=False
                    )
                else:
                    submission.review_indicator_scores_json = None
        else:
            if has_indicator_scores:
                raise BusinessError("本任务未关联课程指标点，请勿提交分项得分", 400)
            if has_flat_score:
                v = _validate_review_score_value(review_score, "评分")
                submission.review_score = v
                submission.review_indicator_scores_json = None
    if member_scores is not None:
        if submission.review_score is None:
            raise BusinessError("请先填写团队评分，再填写队员个人评分", 400)
        if not isinstance(member_scores, dict):
            raise BusinessError("队员个人评分格式无效", 400)
        members = _team_member_items(submission.team_id)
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
            normalized[uid] = _validate_review_score_value(raw_score, "队员个人评分")
        missing = [m for m in members if int(m["user_id"]) not in normalized]
        if missing:
            names = "、".join(m.get("name") or m.get("student_no") or str(m["user_id"]) for m in missing)
            raise BusinessError(f"请为所有队员填写个人评分（缺少：{names}）", 400)
        now = datetime.utcnow()
        for uid, individual_score in normalized.items():
            row = TaskMemberScore.query.filter_by(
                submission_id=submission.id, user_id=uid
            ).first()
            if not row:
                row = TaskMemberScore(
                    submission_id=submission.id,
                    task_id=submission.task_id,
                    team_id=submission.team_id,
                    user_id=uid,
                )
                db.session.add(row)
            row.individual_score = individual_score
            row.final_score = _task_member_final_score(submission.review_score, individual_score)
            row.graded_by = reviewer_id
            row.graded_at = now
    elif submission.review_score is not None:
        for row in TaskMemberScore.query.filter_by(submission_id=submission.id).all():
            row.final_score = _task_member_final_score(submission.review_score, row.individual_score)
            row.graded_by = reviewer_id
            row.graded_at = datetime.utcnow()
    # 是否存在反馈完成
    if feedback_completed is not None:
        submission.feedback_completed = bool(feedback_completed)
    submission.reviewer_id = reviewer_id
    submission.reviewed_at = datetime.utcnow()
    db.session.commit()
    return submission

# 驳回提交
def reject_submission(reviewer_id, submission_id, feedback):
    # 获取操作员
    reviewer = User.query.get(reviewer_id)
    # 操作员不存在或操作员不是教师或管理员
    if not reviewer or reviewer.role != "teacher":
        raise BusinessError("无权限驳回", 403)
    # 获取任务提交
    submission = TaskSubmission.query.get(submission_id)
    # 任务提交不存在
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    # 任务提交状态不为已完成
    if submission.status != "completed":
        raise BusinessError("仅已提交状态可驳回", 400)
    submission.status = "rejected"
    submission.feedback = (feedback or "").strip()
    submission.feedback_completed = False
    TaskMemberScore.query.filter_by(submission_id=submission.id).delete()
    submission.reviewer_id = reviewer_id
    submission.reviewed_at = datetime.utcnow()
    db.session.commit()
    return submission

# 完成反馈
def complete_feedback(reviewer_id, submission_id):
    # 获取操作员
    reviewer = User.query.get(reviewer_id)
    # 操作员不存在或操作员不是教师或管理员
    if not reviewer or reviewer.role != "teacher":
        raise BusinessError("无权限操作", 403)
    # 获取任务提交
    submission = TaskSubmission.query.get(submission_id)
    # 任务提交不存在
    if not submission:
        raise BusinessError("提交记录不存在", 404)
    submission.feedback_completed = True
    submission.reviewer_id = reviewer_id
    submission.reviewed_at = datetime.utcnow()
    db.session.commit()
    return submission

# 获取用户团队绑定
def _get_user_team_binding(user_id):
    # 获取用户团队绑定
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    # 用户团队绑定不存在
    if not binding:
        raise BusinessError("请先加入团队", 400)
    # 返回用户团队绑定
    return binding

# 创建团队成员任务
def create_team_member_task(leader_id, payload):
    # 获取用户团队绑定
    binding = _get_user_team_binding(leader_id)
    # 用户团队绑定不是队长
    if not binding.is_leader:
        raise BusinessError("仅队长可发布队内任务", 403)
    # 获取团队
    team = Team.query.get(binding.team_id)
    # 团队不存在
    if not team:
        raise BusinessError("团队不存在", 404)
    # 清理标题
    title = (payload.get("title") or "").strip()
    # 标题为空
    if not title:
        raise BusinessError("任务标题不能为空", 400)
    # 获取任务接收队员ID
    assignee_user_id = int(payload.get("assignee_user_id") or 0)
    # 任务接收队员ID为空
    if not assignee_user_id:
        raise BusinessError("请选择任务接收队员", 400)
    # 获取任务接收队员团队绑定
    assignee_binding = TeamMember.query.filter_by(
        team_id=binding.team_id, user_id=assignee_user_id
    ).first()
    # 任务接收队员团队绑定不存在
    if not assignee_binding:
        raise BusinessError("只能分配给本队队员", 400)
    # 获取截止时间
    deadline_raw = payload.get("deadline")
    # 截止时间不为空，则转换为日期时间
    deadline = datetime.fromisoformat(deadline_raw) if deadline_raw else None
    # 创建团队成员任务
    task = TeamMemberTask(
        team_id=binding.team_id,
        title=title,
        description=(payload.get("description") or "").strip(),
        assignee_user_id=assignee_user_id,
        created_by=leader_id,
        deadline=deadline,
        status="pending",
    )
    db.session.add(task)
    db.session.commit()
    item = task.to_dict()
    assignee_user = User.query.get(task.assignee_user_id)
    creator = User.query.get(task.created_by)
    item["assignee_name"] = (assignee_user.name or assignee_user.username) if assignee_user else ""
    item["creator_name"] = (creator.name or creator.username) if creator else ""
    return item

# 丰富团队成员任务
def _enrich_team_member_task(task):
    # 获取任务
    item = task.to_dict()
    # 获取任务接收队员
    assignee_user = User.query.get(task.assignee_user_id)
    # 获取任务创建者
    creator = User.query.get(task.created_by)
    # 获取任务审核者
    reviewer = User.query.get(task.reviewed_by) if getattr(task, "reviewed_by", None) else None
    item["assignee_name"] = (assignee_user.name or assignee_user.username) if assignee_user else ""
    item["creator_name"] = (creator.name or creator.username) if creator else ""
    item["reviewed_by_name"] = (reviewer.name or reviewer.username) if reviewer else ""
    files = _parse_files(task.files_json)
    item["files"] = [
        {"index": idx, "name": _normalize_file_item(file_item)["original_name"]}
        for idx, file_item in enumerate(files)
    ]
    return item

# 获取我的团队成员任务
def list_my_team_member_tasks(user_id):
    # 获取用户团队绑定
    binding = _get_user_team_binding(user_id)
    # 获取团队ID
    team_id = binding.team_id
    # 获取团队成员任务查询
    query = TeamMemberTask.query.filter_by(team_id=team_id)
    # 用户团队绑定不是队长
    if not binding.is_leader:
        query = query.filter_by(assignee_user_id=user_id)
    # 获取团队成员任务列表
    rows = query.order_by(TeamMemberTask.id.desc()).all()
    # 返回团队成员任务列表
    return [_enrich_team_member_task(row) for row in rows]

# 提交团队成员任务
def submit_team_member_task(user_id, task_id, content="", file_paths=None):
    # 获取用户团队绑定
    binding = _get_user_team_binding(user_id)
    # 获取团队成员任务
    task = TeamMemberTask.query.get(task_id)
    # 团队成员任务不存在
    if not task:
        raise BusinessError("队内任务不存在", 404)
    # 团队成员任务团队ID不等于用户团队绑定团队ID
    if task.team_id != binding.team_id:
        raise BusinessError("无权操作该任务", 403)
    # 用户ID不等于任务接收队员ID
    if user_id != task.assignee_user_id:
        raise BusinessError("仅接收人可提交队内任务", 403)
    # 任务状态为已确认
    if task.status == "confirmed":
        raise BusinessError("任务已确认，不可再次提交", 400)
    # 清理内容
    task.submit_content = (content or "").strip()
    # 设置文件路径
    task.files_json = json.dumps(file_paths or [], ensure_ascii=False)
    task.status = "submitted"
    task.feedback = ""
    task.reviewed_by = None
    task.reviewed_at = None
    task.submitted_at = datetime.utcnow()
    db.session.commit()
    return _enrich_team_member_task(task)

# 收回团队成员任务
def withdraw_team_member_task(user_id, task_id):
    # 获取用户团队绑定
    binding = _get_user_team_binding(user_id)
    # 获取团队成员任务
    task = TeamMemberTask.query.get(task_id)
    # 团队成员任务不存在
    if not task:
        raise BusinessError("队内任务不存在", 404)
    # 团队成员任务团队ID不等于用户团队绑定团队ID
    if task.team_id != binding.team_id:
        raise BusinessError("无权操作该任务", 403)
    # 用户ID不等于任务接收队员ID
    if user_id != task.assignee_user_id:
        raise BusinessError("仅接收人可撤回提交", 403)
    # 任务状态不为已提交
    if task.status != "submitted":
        raise BusinessError("当前状态不可撤回", 400)
    task.status = "withdrawn"
    task.reviewed_by = None
    task.reviewed_at = None
    db.session.commit()
    return _enrich_team_member_task(task)

# 审核团队成员任务
def review_team_member_task(leader_id, task_id, action, feedback=""):
    binding = _get_user_team_binding(leader_id)
    if not binding.is_leader:
        raise BusinessError("仅队长可审核队内任务", 403)
    task = TeamMemberTask.query.get(task_id)
    if not task:
        raise BusinessError("队内任务不存在", 404)
    if task.team_id != binding.team_id:
        raise BusinessError("无权审核该任务", 403)
    if task.status != "submitted":
        raise BusinessError("仅已提交状态可审核", 400)
    if action == "confirm":
        task.status = "confirmed"
        task.feedback = (feedback or "").strip()
    elif action == "reject":
        task.status = "rejected"
        task.feedback = (feedback or "").strip() or "请按要求修改后重新提交"
    else:
        raise BusinessError("审核动作非法", 400)
    task.reviewed_by = leader_id
    task.reviewed_at = datetime.utcnow()
    db.session.commit()
    return _enrich_team_member_task(task)

# 获取团队成员任务文件路径
def get_team_member_task_file_path(user_id, task_id, file_index):
    binding = _get_user_team_binding(user_id)
    task = TeamMemberTask.query.get(task_id)
    if not task:
        raise BusinessError("队内任务不存在", 404)
    if task.team_id != binding.team_id:
        raise BusinessError("无权下载该附件", 403)
    if user_id not in {task.assignee_user_id, task.created_by} and not binding.is_leader:
        raise BusinessError("无权下载该附件", 403)
    files = _parse_files(task.files_json)
    if file_index < 0 or file_index >= len(files):
        raise BusinessError("附件不存在", 404)
    normalized = _normalize_file_item(files[file_index])
    if not normalized["stored_path"]:
        raise BusinessError("附件路径无效", 400)
    return normalized["stored_path"], normalized["original_name"]

# 删除团队成员任务
def delete_team_member_task(leader_id, task_id):
    binding = _get_user_team_binding(leader_id)
    if not binding.is_leader:
        raise BusinessError("仅队长可删除队内任务", 403)
    task = TeamMemberTask.query.get(task_id)
    if not task:
        raise BusinessError("队内任务不存在", 404)
    if task.team_id != binding.team_id:
        raise BusinessError("无权删除该任务", 403)
    if task.status == "confirmed":
        raise BusinessError("已确认任务不可删除", 400)
    db.session.delete(task)
    db.session.commit()
