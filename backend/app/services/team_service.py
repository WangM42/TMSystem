"""团队：团队创建、管理、审核等业务逻辑。"""
import secrets
from datetime import datetime
from io import BytesIO

import pandas as pd
from sqlalchemy.exc import IntegrityError
from app.common.exception import BusinessError
from app.common.pagination import build_legacy_list_data, build_pagination_data, parse_pagination_args
from app.extensions.database import db
from app.models.achievement import Achievement, AchievementMemberScore, AchievementVersion
from app.models.chat import ChatMessage
from app.models.grade import GradeMemberScore, GradeRecord
from app.models.task import TaskMemberScore, TaskSubmission, TeamMemberTask
from app.models.team import Team, TeamMember
from app.models.topic import TopicSelection
from app.models.user import User


# 生成邀请码
def _generate_invite_code():
    return secrets.token_hex(4)


# 获取成员绑定
def _get_member_binding(user_id):
    return TeamMember.query.filter_by(user_id=user_id).first()

# 验证是否学生
def _must_be_student(user_id):
    user = User.query.get(user_id)
    if not user:
        raise BusinessError("用户不存在", 404)
    if user.role != "student":
        raise BusinessError("仅学生可进行团队操作", 403)
    return user

# 创建团队
def create_team(user_id, payload):
    _must_be_student(user_id)
    if _get_member_binding(user_id):
        raise BusinessError("一人仅能加入一个团队", 400)

    team_name = (payload.get("team_name") or "").strip()
    slogan = (payload.get("slogan") or "").strip()
    if not team_name:
        raise BusinessError("团队名称不能为空", 400)
    if Team.query.filter_by(team_name=team_name).first():
        raise BusinessError("团队名称已存在", 409)

    # 生成邀请码
    invite_code = _generate_invite_code()
    # 邀请码已存在，则生成新的邀请码
    while Team.query.filter_by(invite_code=invite_code).first():
        invite_code = _generate_invite_code()

    team = Team(
        team_name=team_name,
        slogan=slogan,
        invite_code=invite_code,
        created_by=user_id,
        review_status="pending",
        is_locked=False,
    )
    db.session.add(team)
    db.session.flush()

    leader = TeamMember(team_id=team.id, user_id=user_id, is_leader=True)
    db.session.add(leader)
    db.session.commit()
    return team

# 获取我的团队
def get_my_team(user_id):
    binding = _get_member_binding(user_id)
    if not binding:
        return None
    return binding.team

# 获取团队成员
def get_team_members(team_id):
    return [m.to_dict() for m in TeamMember.query.filter_by(team_id=team_id).all()]


# 获取任课教师本班级未加入团队的学生
def list_unassigned_students_for_review(operator_id, page=1, page_size=10):
    operator = _must_teacher_for_review(operator_id)
    if not operator.class_id:
        return _wrap_paginated([], page, page_size, 0)
    pagination = (
        User.query.outerjoin(TeamMember, TeamMember.user_id == User.id)
        .filter(User.role == "student")
        .filter(User.class_id == operator.class_id)
        .filter(TeamMember.id.is_(None))
        .order_by(User.student_no.asc(), User.id.asc())
        .paginate(page=page, per_page=page_size, error_out=False)
    )
    return _wrap_paginated(
        [u.to_dict() for u in pagination.items],
        pagination.page,
        pagination.per_page,
        pagination.total,
    )


# 任课教师将未加入团队的学生指定到本班级团队
def assign_unassigned_student(operator_id, team_id, student_user_id):
    operator = _must_teacher_for_review(operator_id)
    target_team = Team.query.get(team_id)
    if not target_team:
        raise BusinessError("目标团队不存在", 404)
    if not _teacher_can_access_team(operator, team_id):
        raise BusinessError("无权限指定到所选团队", 403)
    student = User.query.get(student_user_id)
    if not student or student.role != "student":
        raise BusinessError("学生不存在", 404)
    if student.class_id != operator.class_id:
        raise BusinessError("仅可指定本班级学生", 403)
    if _get_member_binding(student_user_id):
        raise BusinessError("该学生已加入团队", 400)
    member = TeamMember(team_id=team_id, user_id=student_user_id, is_leader=False)
    db.session.add(member)
    db.session.commit()
    return member

# 更新团队
def update_team(user_id, team_id, payload):
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if team.is_locked:
        raise BusinessError("团队已锁定，无法修改", 400)

    leader_binding = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not leader_binding or not leader_binding.is_leader:
        raise BusinessError("仅队长可修改团队信息", 403)

    team_name = payload.get("team_name")
    if team_name is not None:
        team_name = team_name.strip()
        if not team_name:
            raise BusinessError("团队名称不能为空", 400)
        existed = Team.query.filter(Team.team_name == team_name, Team.id != team_id).first()
        if existed:
            raise BusinessError("团队名称已存在", 409)
        team.team_name = team_name
    # 更新团队口号
    if payload.get("slogan") is not None:
        team.slogan = (payload.get("slogan") or "").strip()
    db.session.commit()
    # 返回团队
    return team

# 加入团队
def join_team_by_invite(user_id, invite_code):
    # 验证是否学生
    _must_be_student(user_id)
    if _get_member_binding(user_id):
        raise BusinessError("你已在其他团队中，无法重复加入", 400)
    team = Team.query.filter_by(invite_code=(invite_code or "").strip()).first()
    if not team:
        raise BusinessError("邀请码无效", 404)
    if team.is_locked:
        raise BusinessError("团队已锁定，无法加入", 400)
    member = TeamMember(team_id=team.id, user_id=user_id, is_leader=False)
    db.session.add(member)
    db.session.commit()
    return team

# 移除成员
def remove_member(user_id, team_id, member_user_id):
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if team.is_locked:
        raise BusinessError("团队已锁定，无法移除成员", 400)

    leader = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not leader or not leader.is_leader:
        raise BusinessError("仅队长可移除成员", 403)
    target = TeamMember.query.filter_by(team_id=team_id, user_id=member_user_id).first()
    if not target:
        raise BusinessError("成员不存在", 404)
    if target.is_leader:
        raise BusinessError("请先更换队长，再移除该成员", 400)
    db.session.delete(target)
    db.session.commit()

# 更换队长
def change_leader(user_id, team_id, new_leader_user_id):
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if team.is_locked:
        raise BusinessError("团队已锁定，无法更换队长", 400)
    current = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not current or not current.is_leader:
        raise BusinessError("仅当前队长可更换队长", 403)
    new_leader = TeamMember.query.filter_by(
        team_id=team_id, user_id=new_leader_user_id
    ).first()
    if not new_leader:
        raise BusinessError("新队长必须是当前团队成员", 400)
    current.is_leader = False
    new_leader.is_leader = True
    db.session.commit()

# 提交团队审核
def submit_team_review(user_id, team_id):
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    leader = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not leader or not leader.is_leader:
        raise BusinessError("仅队长可提交审核", 403)
    team.is_locked = True
    team.review_status = "pending"
    db.session.commit()
    return team

# 审核团队
def review_team(operator_id, team_id, action, reason=""):
    operator = _must_teacher_for_review(operator_id)
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if not _teacher_can_access_team(operator, team_id):
        raise BusinessError("仅可审核本班级团队", 403)
    if action == "approve":
        team.review_status = "approved"
        team.reject_reason = ""
        team.is_locked = True
    elif action == "reject":
        team.review_status = "rejected"
        team.reject_reason = (reason or "").strip() or "未通过审核"
        # 驳回后允许队伍继续调整成员/信息并再次提交审核。
        team.is_locked = False
    else:
        raise BusinessError("审核动作非法", 400)
    db.session.commit()
    return team

def _wrap_paginated(items, page, page_size, total):
    return {
        "items": items,
        "data": items,
        "list": items,
        "rows": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }


# 获取团队列表
def list_teams_for_review(operator_id, status="", page=1, page_size=10):
    operator = _must_teacher_for_review(operator_id)
    query = (
        Team.query.join(TeamMember, TeamMember.team_id == Team.id)
        .join(User, User.id == TeamMember.user_id)
        .group_by(Team.id)
        .having(db.func.count(TeamMember.id) > 0)
        .having(db.func.count(db.func.distinct(User.class_id)) == 1)
        .having(db.func.min(User.class_id) == operator.class_id)
    )
    if status:
        query = query.filter(Team.review_status == status)
    pagination = query.order_by(Team.id.desc()).paginate(page=page, per_page=page_size, error_out=False)
    rows = []
    for t in pagination.items:
        item = t.to_dict()
        item["member_count"] = len(t.members)
        rows.append(item)
    return _wrap_paginated(rows, pagination.page, pagination.per_page, pagination.total)

# 管理员查看全部团队（只读列表）
def list_teams_for_admin(operator_id, status="", page=1, page_size=10):
    _must_admin(operator_id)
    query = Team.query
    if status:
        query = query.filter(Team.review_status == status)
    all_rows = []
    for t in query.order_by(Team.id.desc()).all():
        item = t.to_dict()
        item["member_count"] = len(t.members)
        all_rows.append(item)
    total = len(all_rows)
    start = max(page - 1, 0) * page_size
    end = start + page_size
    return {
        "items": all_rows[start:end],
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }


# 获取团队分组列表
def list_team_groups_for_review(operator_id, group_by="class", status="", page=1, page_size=10):
    team_page = list_teams_for_review(operator_id, status, page=1, page_size=100000)
    teams = team_page["items"]
    grouped = {}
    for t in teams:
        team_id = t["id"]
        if group_by == "topic_category":
            selection = TopicSelection.query.filter_by(team_id=team_id).first()
            if not selection or not selection.topic:
                key = "未选题"
            else:
                key = selection.topic.category or "未分类课题"
        else:
            members = TeamMember.query.filter_by(team_id=team_id).all()
            class_names = []
            for m in members:
                if m.user and m.user.class_info and m.user.class_info.class_name:
                    class_names.append(m.user.class_info.class_name)
            class_names = sorted(set(class_names))
            if not class_names:
                key = "未分班"
            elif len(class_names) == 1:
                key = class_names[0]
            else:
                key = "混合班级"

        if key not in grouped:
            grouped[key] = {"group_name": key, "teams": [], "pending_count": 0}
        grouped[key]["teams"].append(t)
        if t.get("review_status") == "pending":
            grouped[key]["pending_count"] += 1

    group_items = sorted(grouped.values(), key=lambda x: x["group_name"])
    total = len(group_items)
    start = max(page - 1, 0) * page_size
    end = start + page_size
    return {
        "items": group_items[start:end],
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size if page_size else 0,
    }

# 调整成员（仅任课教师，且源团队与目标团队均须为本班）
def adjust_member(operator_id, team_id, user_id, target_team_id):
    operator = _must_teacher_for_review(operator_id)
    if not _teacher_can_access_team(operator, team_id):
        raise BusinessError("无权限调整该团队成员", 403)
    if not _teacher_can_access_team(operator, target_team_id):
        raise BusinessError("无权限调整到所选目标团队", 403)
    binding = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not binding:
        raise BusinessError("成员不在当前团队", 404)
    target_team = Team.query.get(target_team_id)
    if not target_team:
        raise BusinessError("目标团队不存在", 404)
    if binding.is_leader:
        raise BusinessError("队长不可直接调整，请先更换队长", 400)
    binding.team_id = target_team_id
    db.session.commit()

# 验证是否管理员
def _must_admin(user_id):
    user = User.query.get(user_id)
    if not user or user.role != "admin":
        raise BusinessError("仅管理员可执行该操作", 403)
    return user


def _must_teacher_for_review(user_id):
    user = User.query.get(user_id)
    if not user or user.role != "teacher":
        raise BusinessError("仅任课教师可操作团队审核", 403)
    return user


# 获取团队班级ID
def _team_class_ids(team_id):
    members = TeamMember.query.filter_by(team_id=team_id).all()
    return {
        m.user.class_id
        for m in members
        if m.user and m.user.class_id is not None
    }

# 验证是否教师可访问团队
def _teacher_can_access_team(operator, team_id):
    if operator.role == "admin":
        return True
    if operator.role != "teacher":
        return False
    if not operator.class_id:
        return False
    class_ids = _team_class_ids(team_id)
    return bool(class_ids) and class_ids == {operator.class_id}

# 验证是否教师可审核团队
def can_review_team(operator_id, team_id):
    operator = _must_teacher_for_review(operator_id)
    return _teacher_can_access_team(operator, team_id)

# 获取团队统计
def get_team_statistics(operator_id):
    _must_admin(operator_id)
    # 获取团队列表
    teams = Team.query.all()
    # 获取团队成员列表
    members = TeamMember.query.all()

    status_counts = {"pending": 0, "approved": 0, "rejected": 0}
    # 遍历团队列表
    for t in teams:
        status_counts[t.review_status] = status_counts.get(t.review_status, 0) + 1
    # 创建班级分组
    class_group = {}
    topic_category_group = {}
    # 遍历团队列表
    for t in teams:
        # 获取团队成员列表
        member_rows = TeamMember.query.filter_by(team_id=t.id).all()
        # 创建班级名称列表
        class_names = sorted(
            {
                m.user.class_info.class_name
                for m in member_rows
                if m.user and m.user.class_info and m.user.class_info.class_name
            }
        )
        # 如果班级名称列表为空，则设置为未分班
        if not class_names:
            cls_key = "未分班"
        # 如果班级名称列表只有一个，则设置为班级名称
        elif len(class_names) == 1:
            cls_key = class_names[0]
        # 如果班级名称列表有多个，则设置为混合班级
        else:
            cls_key = "混合班级"
        # 添加到班级分组
        class_group[cls_key] = class_group.get(cls_key, 0) + 1
        # 获取团队选题
        sel = TopicSelection.query.filter_by(team_id=t.id).first()
        # 如果团队选题不存在，则设置为未选题
        if not sel or not sel.topic:
            cate = "未选题"
        else:
            cate = sel.topic.category or "未分类课题"
        # 添加到课题类型分组
        topic_category_group[cate] = topic_category_group.get(cate, 0) + 1

    # 计算平均每队人数
    avg_members = round((len(members) / len(teams)), 2) if teams else 0
    # 返回团队统计
    return {
        "total_teams": len(teams),
        "total_members": len(members),
        "avg_members_per_team": avg_members,
        "status_counts": status_counts,
        "class_group": class_group,
        "topic_category_group": topic_category_group,
    }

# 导出所有团队Excel
def export_all_teams_excel(operator_id):
    _must_admin(operator_id)
    # 获取团队列表
    teams = Team.query.order_by(Team.id.asc()).all()
    # 创建结果列表
    rows = []
    # 遍历团队列表
    for t in teams:
        # 获取团队成员列表
        member_rows = TeamMember.query.filter_by(team_id=t.id).all()
        # 创建成员名称列表
        member_names = []
        # 创建班级名称列表
        class_names = []
        # 遍历团队成员列表
        for m in member_rows:
            if m.user:
                member_names.append(m.user.name or m.user.username)
                if m.user.class_info and m.user.class_info.class_name:
                    class_names.append(m.user.class_info.class_name)
        # 获取团队选题
        sel = TopicSelection.query.filter_by(team_id=t.id).first()
        # 如果团队选题不存在，则设置为未选题
        topic_title = sel.topic.title if sel and sel.topic else ""
        # 如果团队选题类型不存在，则设置为未分类课题
        topic_category = sel.topic.category if sel and sel.topic else ""
        # 添加到结果列表
        rows.append(
            {
                "团队ID": t.id,
                "团队名称": t.team_name,
                "口号": t.slogan or "",
                "审核状态": t.review_status,
                "成员数量": len(member_rows),
                "成员名单": "、".join(member_names),
                "班级分布": "、".join(sorted(set(class_names))),
                "课题标题": topic_title or "",
                "课题类型": topic_category or "",
                "驳回原因": t.reject_reason or "",
                "创建时间": t.created_at.isoformat() if t.created_at else "",
            }
        )
    # 创建DataFrame
    df = pd.DataFrame(rows)
    # 创建字节流
    buf = BytesIO()
    # 导出Excel文件
    df.to_excel(buf, index=False, engine="openpyxl")
    # 设置指针到开始
    buf.seek(0)
    # 生成文件名
    filename = f"teams_export_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, filename

# 强制解散团队
def force_dissolve_team(operator_id, team_id, reason=""):
    _must_admin(operator_id)
    # 获取团队
    team = Team.query.get(team_id)
    # 如果团队不存在，则抛出错误
    if not team:
        raise BusinessError("团队不存在", 404)

    # 先清理关联业务数据，避免外键冲突/脏数据。
    ChatMessage.query.filter_by(team_id=team_id).delete()
    TeamMemberTask.query.filter_by(team_id=team_id).delete()
    TaskMemberScore.query.filter_by(team_id=team_id).delete()
    AchievementMemberScore.query.filter_by(team_id=team_id).delete()
    TaskSubmission.query.filter_by(team_id=team_id).delete()
    TopicSelection.query.filter_by(team_id=team_id).delete()
    GradeMemberScore.query.filter_by(team_id=team_id).delete()
    GradeRecord.query.filter_by(team_id=team_id).delete()
    # 获取团队成果
    achievement = Achievement.query.filter_by(team_id=team_id).first()
    # 如果团队成果存在，则清理关联业务数据
    if achievement:
        # 如果团队成果是优秀成果且公开展示，则保留团队名称
        preserve_showcase = bool(
            achievement.is_excellent and achievement.showcase_public
        )
        # 如果团队成果已归入成果库，则保留团队名称
        preserve_library = achievement.archived_at is not None
        # 如果团队成果是优秀成果且公开展示或已归入成果库，则保留团队名称
        if preserve_showcase or preserve_library:
            # 获取团队名称
            snap = (team.team_name or "").strip() or f"团队{team_id}"
            try:
                # 开始嵌套事务
                with db.session.begin_nested():
                    achievement.showcase_team_name_snapshot = snap
                    achievement.team_id = None
                    db.session.flush()
            except IntegrityError as exc:
                raise BusinessError(
                    "无法解散该团队：成果已参与公开展示或已归入成果库，需将 achievement.team_id 置空。"
                    "请先将数据库中该列改为可空（并确保已增加 showcase_team_name_snapshot 字段）后再试。",
                    409,
                ) from exc
        else:
            AchievementMemberScore.query.filter_by(achievement_id=achievement.id).delete()
            AchievementVersion.query.filter_by(achievement_id=achievement.id).delete()
            db.session.delete(achievement)
    # 清理团队成员
    TeamMember.query.filter_by(team_id=team_id).delete()
    # 删除团队
    db.session.delete(team)
    # 提交事务
    db.session.commit()
    # 返回结果
    return {"team_id": team_id, "reason": (reason or "").strip() or "管理员强制解散"}
