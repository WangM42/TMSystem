"""用户：用户管理、导入导出、权限控制等业务逻辑。"""
import json
import os
from datetime import datetime
from uuid import uuid4

from flask_bcrypt import generate_password_hash
from sqlalchemy import delete, or_
from sqlalchemy.exc import IntegrityError

from app.common.exception import BusinessError
from app.common.pagination import build_pagination_data
from app.extensions.database import db
from app.models.achievement import Achievement, AchievementMemberScore, AchievementVersion
from app.models.attendance import AttendanceRecord, AttendanceRule
from app.models.chat import ChatMessage
from app.models.class_model import ClassModel
from app.models.grade import GradeMemberScore, GradeRecord
from app.models.notice import Notice, SiteMessage
from app.models.task import StageTask, TaskMemberScore, TaskSubmission, TeamMemberTask
from app.models.team import Team, TeamMember
from app.models.topic import Topic, TopicSelection, topic_indicator
from app.models.user import User
from app.services.achievement_service import _purge_achievement_files_and_versions
from app.utils.excel_util import read_excel_rows

VALID_ROLES = {"admin", "teacher", "student"}
IMPORT_PREVIEW_CACHE = {}

# 查询用户
def query_users(student_no=None, name=None, role=None, page=1, page_size=10):
    # 创建查询对象
    query = User.query
    if student_no:
        query = query.filter(User.student_no.like(f"%{student_no}%"))
    if name:
        query = query.filter(
            or_(
                User.name.like(f"%{name}%"),
                User.username.like(f"%{name}%"),
            )
        )
    if role:
        query = query.filter(User.role == role)

    result = query.order_by(User.id.desc()).paginate(
        page=page, per_page=page_size, error_out=False
    )
    return build_pagination_data(result)

# 创建用户
def create_user(payload):
    username = (payload.get("username") or "").strip()
    student_no = (payload.get("student_no") or "").strip()
    name = (payload.get("name") or "").strip()
    password = payload.get("password") or "123456"
    role = (payload.get("role") or "").strip()
    phone = payload.get("phone")
    class_id = payload.get("class_id")

    if not username or not role:
        raise BusinessError("username 和 role 必填", 400)
    if role not in VALID_ROLES:
        raise BusinessError("角色非法", 400)
    if User.query.filter_by(username=username).first():
        raise BusinessError("用户名已存在", 409)

    if class_id in ("", None):
        class_id = None
    elif not ClassModel.query.get(class_id):
        raise BusinessError("班级不存在", 400)

    user = User(
        username=username,
        student_no=student_no or username,
        name=name or username,
        password=generate_password_hash(password).decode("utf-8"),
        role=role,
        phone=phone,
        class_id=class_id,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user

# 更新用户
def update_user(user_id, payload):
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)

    username = payload.get("username")
    if username is not None:
        username = username.strip()
        if not username:
            raise BusinessError("username 不能为空", 400)
        existed = User.query.filter(User.username == username, User.id != user_id).first()
        if existed:
            raise BusinessError("用户名已存在", 409)
        user.username = username

    if payload.get("student_no") is not None:
        user.student_no = payload.get("student_no", "").strip() or user.username
    if payload.get("name") is not None:
        user.name = payload.get("name", "").strip()
    if payload.get("phone") is not None:
        user.phone = payload.get("phone")
    if payload.get("class_id") is not None:
        class_id = payload.get("class_id")
        if class_id in ("", None):
            user.class_id = None
        else:
            if not ClassModel.query.get(class_id):
                raise BusinessError("班级不存在", 400)
            user.class_id = class_id

    role = payload.get("role")
    if role is not None:
        role = role.strip()
        if role not in VALID_ROLES:
            raise BusinessError("角色非法", 400)
        user.role = role

    db.session.commit()
    return user
# 删除团队及其业务从表
def _delete_team_and_dependencies(team_id):
    # 删除团队选题
    tid = team_id
    TopicSelection.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队成果
    ach = Achievement.query.filter_by(team_id=tid).first()
    if ach:
        _purge_achievement_files_and_versions(ach)
        db.session.delete(ach)
    # 删除团队任务提交
    TaskMemberScore.query.filter_by(team_id=tid).delete(synchronize_session=False)
    TaskSubmission.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队成员任务
    TeamMemberTask.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队成绩
    GradeMemberScore.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队成绩记录
    GradeRecord.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队聊天消息
    ChatMessage.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队成员
    TeamMember.query.filter_by(team_id=tid).delete(synchronize_session=False)
    # 删除团队
    tm = Team.query.get(tid)
    # 删除团队
    if tm:
        db.session.delete(tm)


# 删除用户
def delete_user(user_id):
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    if user.role == "admin":
        remaining = User.query.filter(User.role == "admin", User.id != user.id).count()
        if remaining == 0:
            raise BusinessError("不能删除最后一位管理员账号", 400)

    uid = user.id

    for team in list(Team.query.filter_by(created_by=uid).all()):
        alt = TeamMember.query.filter(
            TeamMember.team_id == team.id, TeamMember.user_id != uid
        ).first()
        if alt:
            team.created_by = alt.user_id
        else:
            _delete_team_and_dependencies(team.id)
    # 删除团队成员
    touched_teams = {m.team_id for m in TeamMember.query.filter_by(user_id=uid).all()}
    TeamMember.query.filter_by(user_id=uid).delete(synchronize_session=False)
    # 删除团队
    for tid in touched_teams:
        # 删除团队
        if Team.query.get(tid) and not TeamMember.query.filter_by(team_id=tid).first():
            # 删除团队及其业务从表
            _delete_team_and_dependencies(tid)

    AttendanceRecord.query.filter_by(student_id=uid).delete(synchronize_session=False)
    # 删除签到记录
    for rule in list(AttendanceRule.query.filter_by(created_by=uid).all()):
        # 删除签到记录
        AttendanceRecord.query.filter_by(rule_id=rule.id).delete(synchronize_session=False)
    # 删除签到规则
    AttendanceRule.query.filter_by(created_by=uid).delete(synchronize_session=False)
    # 删除聊天消息
    ChatMessage.query.filter_by(sender_id=uid).delete(synchronize_session=False)
    # 删除站内消息
    SiteMessage.query.filter_by(user_id=uid).delete(synchronize_session=False)
    # 删除通知
    notice_ids = [n.id for n in Notice.query.filter_by(sender_id=uid).all()]
    # 删除通知
    if notice_ids:
        # 删除站内消息
        SiteMessage.query.filter(SiteMessage.notice_id.in_(notice_ids)).delete(
            synchronize_session=False
        )
    # 删除通知
    Notice.query.filter_by(sender_id=uid).delete(synchronize_session=False)
    # 删除个人成绩
    GradeMemberScore.query.filter_by(user_id=uid).delete(synchronize_session=False)
    # 删除成果个人评分
    AchievementMemberScore.query.filter_by(user_id=uid).delete(synchronize_session=False)
    # 删除阶段任务个人评分
    TaskMemberScore.query.filter_by(user_id=uid).delete(synchronize_session=False)
    # 删除团队成员任务
    TeamMemberTask.query.filter(
        or_(TeamMemberTask.assignee_user_id == uid, TeamMemberTask.created_by == uid)
    ).delete(synchronize_session=False)
    # 删除团队成员任务
    TeamMemberTask.query.filter(TeamMemberTask.reviewed_by == uid).update(
        {TeamMemberTask.reviewed_by: None}, synchronize_session=False
    )
    # 删除任务提交
    submission_ids = [
        row.id
        for row in TaskSubmission.query.filter(
            or_(TaskSubmission.submitted_by == uid, TaskSubmission.reviewer_id == uid)
        ).all()
    ]
    if submission_ids:
        TaskMemberScore.query.filter(TaskMemberScore.submission_id.in_(submission_ids)).delete(
            synchronize_session=False
        )
    TaskSubmission.query.filter(
        or_(TaskSubmission.submitted_by == uid, TaskSubmission.reviewer_id == uid)
    ).delete(synchronize_session=False)
    # 删除阶段任务（逐条删除以便清理任务-指标点关联）
    for st in list(StageTask.query.filter_by(teacher_id=uid).all()):
        TaskMemberScore.query.filter_by(task_id=st.id).delete(synchronize_session=False)
        TaskSubmission.query.filter_by(task_id=st.id).delete(synchronize_session=False)
        db.session.delete(st)
    # 删除选题
    for top in list(Topic.query.filter_by(teacher_id=uid).all()):
        TopicSelection.query.filter_by(topic_id=top.id).delete(synchronize_session=False)
        db.session.execute(delete(topic_indicator).where(topic_indicator.c.topic_id == top.id))
        db.session.delete(top)
    # 删除团队成果
    for ach in list(Achievement.query.filter_by(created_by=uid).all()):
        _purge_achievement_files_and_versions(ach)
        db.session.delete(ach)
    # 删除成果审核
    Achievement.query.filter(Achievement.reviewer_id == uid).update(
        {Achievement.reviewer_id: None}, synchronize_session=False
    )
    # 删除成果归档
    Achievement.query.filter(Achievement.archived_by == uid).update(
        {Achievement.archived_by: None}, synchronize_session=False
    )
    # 删除成果展示
    Achievement.query.filter(Achievement.showcase_by == uid).update(
        {Achievement.showcase_by: None}, synchronize_session=False
    )
    # 删除成果版本
    AchievementVersion.query.filter_by(uploaded_by=uid).delete(synchronize_session=False)
    # 删除成果版本审核
    AchievementVersion.query.filter(AchievementVersion.leader_reviewer_id == uid).update(
        {AchievementVersion.leader_reviewer_id: None}, synchronize_session=False
    )
    # 删除团队成绩记录
    GradeRecord.query.filter(GradeRecord.graded_by == uid).update(
        {GradeRecord.graded_by: None}, synchronize_session=False
    )
    # 删除团队成员成绩
    GradeMemberScore.query.filter(GradeMemberScore.graded_by == uid).update(
        {GradeMemberScore.graded_by: None}, synchronize_session=False
    )   
    # 删除用户头像
    if user.avatar_path and os.path.isfile(user.avatar_path):
        try:
            os.remove(user.avatar_path)
        except OSError:
            pass
    # 删除用户
    db.session.delete(user)
    try:
        # 提交删除
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise BusinessError(
            "删除失败：该用户仍存在无法自动清理的关联数据，请先处理相关业务或联系管理员。",
            409,
        )


# 重置密码
def reset_password(user_id, password="123456"):
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    user.password = generate_password_hash(password).decode("utf-8")
    db.session.commit()
    return user


# 设置用户状态
def set_user_active(user_id, is_active):
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    user.is_active = bool(is_active)
    db.session.commit()
    return user

# 写入导入日志
def _write_import_log(payload):
    log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.abspath(os.path.join(log_dir, "import_user.log"))
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")


# 预览学生导入
def preview_students_import(file_path):
    # 读取Excel行
    rows = read_excel_rows(file_path)
    # 创建有效行列表
    valid_rows = []
    # 创建错误行列表
    error_rows = []
    # 创建已见学号集合
    seen_student_no = set()
    # 遍历Excel行
    for idx, row in enumerate(rows, start=2):
        student_no = str(row.get("student_no", "")).strip()
        name = str(row.get("name", "")).strip()
        phone = str(row.get("phone", "")).strip()
        class_name = str(row.get("class_name", "")).strip()

        reason = ""
        if not student_no:
            reason = "student_no 不能为空"
        elif student_no in seen_student_no:
            reason = "Excel 内学号重复"
        elif User.query.filter_by(student_no=student_no).first():
            reason = "学号已存在"

        class_id = None
        if not reason and class_name:
            class_info = ClassModel.query.filter_by(class_name=class_name).first()
            if not class_info:
                reason = "班级不存在"
            else:
                class_id = class_info.id

        if reason:
            error_rows.append(
                {
                    "row_no": idx,
                    "student_no": student_no,
                    "name": name,
                    "phone": phone,
                    "class_name": class_name,
                    "error": reason,
                }
            )
        else:
            seen_student_no.add(student_no)
            valid_rows.append(
                {
                    "student_no": student_no,
                    "username": student_no,
                    "name": name or student_no,
                    "phone": phone,
                    "class_id": class_id,
                    "class_name": class_name,
                    "role": "student",
                }
            )

    # 生成Token
    token = uuid4().hex
    # 缓存导入预览数据
    IMPORT_PREVIEW_CACHE[token] = {
        "valid_rows": valid_rows,
        "error_rows": error_rows,
        "created_at": datetime.utcnow().isoformat(),
    }

    return {
        "token": token,
        "total": len(rows),
        "valid_count": len(valid_rows),
        "error_count": len(error_rows),
        "valid_rows": valid_rows[:50],
        "error_rows": error_rows[:50],
    }

# 提交学生导入
def commit_students_import(token, default_password="123456", operator="system"):
    # 获取导入预览数据
    data = IMPORT_PREVIEW_CACHE.get(token)
    if not data:
        raise BusinessError("导入预览已过期，请重新上传", 400)

    valid_rows = data.get("valid_rows", [])
    if not valid_rows:
        raise BusinessError("无可导入数据", 400)

    # 创建用户列表
    users = []
    # 遍历有效行
    for row in valid_rows:
        user = User(
            username=row["username"],
            student_no=row["student_no"],
            name=row["name"],
            phone=row.get("phone") or "",
            role="student",
            class_id=row.get("class_id"),
            password=generate_password_hash(default_password).decode("utf-8"),
            is_active=True,
        )
        users.append(user)

    db.session.bulk_save_objects(users)
    db.session.commit()

    # 写入导入日志
    _write_import_log(
        {
            "time": datetime.utcnow().isoformat(),
            "operator": operator,
            "token": token,
            "imported_count": len(users),
            "error_count": len(data.get("error_rows", [])),
        }
    )
    return {
        "imported_count": len(users),
        "error_count": len(data.get("error_rows", [])),
    }

# 获取导入错误
def get_import_errors(token):
    data = IMPORT_PREVIEW_CACHE.get(token)
    if not data:
        raise BusinessError("导入记录不存在或已过期", 404)
    return data.get("error_rows", [])
