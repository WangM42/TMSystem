"""评分：团队评分、个人评分、等级计算等业务逻辑。"""
from collections import defaultdict
from datetime import datetime
from io import BytesIO

import pandas as pd
from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.achievement import Achievement, AchievementMemberScore, _parse_indicator_scores_map
from app.models.grade import GradeMemberScore, GradeRecord
from app.models.task import StageTask, TaskMemberScore, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.topic import IndicatorPoint, Topic, TopicSelection
from app.models.user import User
from app.services.team_service import _teacher_can_access_team
from app.services.task_service import _team_topic_outline_id


# 计算等级
def _calc_level(total_score):
    # 总分大于等于90
    if total_score >= 90:
        return "优秀"
    if total_score >= 80:
        return "良好"
    if total_score >= 70:
        return "中等"
    if total_score >= 60:
        return "及格"
    return "不及格"

# 验证分数
def _validate_score(value, field_name):
    score = float(value)
    if score < 0 or score > 100:
        raise BusinessError(f"{field_name} 必须在 0-100 之间", 400)
    return score

# 验证权重
def _validate_weight(value, field_name):
    weight = float(value)
    if weight < 0 or weight > 100:
        raise BusinessError(f"{field_name} 必须在 0-100 之间", 400)
    return weight

# 判断是否为教师/管理员
def _must_teacher(user_id):
    user = User.query.get(user_id)
    if not user or user.role not in {"teacher", "admin"}:
        raise BusinessError("无权限操作", 403)
    return user


# 计算有效权重
def _effective_three_weights(rec):
    # 未设置权重
    if not rec:
        return 34.0, 33.0, 33.0
    # 获取成果权重
    wa = float(rec.team_weight or 34)
    # 获取阶段任务权重
    ws = float(getattr(rec, "stage_task_weight", 33) or 33)
    # 获取个人权重
    wp = float(rec.member_weight or 33)
    # 计算总权重
    s = wa + ws + wp
    # 总权重为100
    if abs(s - 100.0) <= 0.0001:
        return wa, ws, wp
    # 旧版仅「团队 + 个人」两维且和为 100：将原团队权重平分给成果与阶段任务
    if abs(wa + wp - 100.0) <= 0.0001 and abs(s - 100.0) > 0.0001:
        return wa / 2.0, wa / 2.0, wp
    # 总权重为0
    if s <= 0:
        t = 100.0 / 3.0
        return t, t, t
    # 计算权重比例
    scale = 100.0 / s
    # 返回权重比例
    return wa * scale, ws * scale, wp * scale


# 计算团队总分
def _team_subtotal(ach, st, wa, ws):
    # 计算总分
    v = float(ach) * (float(wa) / 100.0) + float(st) * (float(ws) / 100.0)
    return round(max(0.0, min(100.0, v)), 2)

# 计算个人总分
def _member_total_score(ach, st, personal, wa, ws, wp):
    # 计算总分
    v = (
        float(ach) * (float(wa) / 100.0)
        + float(st) * (float(ws) / 100.0)
        + float(personal) * (float(wp) / 100.0)
    )
    return round(max(0.0, min(100.0, v)), 2)

# 获取团队成果审核分
def _resolve_achievement_team_score(team_id):
    # 获取团队成果
    achievement = Achievement.query.filter_by(team_id=team_id).first()
    # 成果不存在
    if not achievement:
        return 0.0
    # 返回成果审核分
    return float(achievement.review_score or 0)


def _achievement_member_score_detail(team_id, user_id):
    achievement = Achievement.query.filter_by(team_id=team_id).first()
    if not achievement:
        return None
    row = AchievementMemberScore.query.filter_by(
        achievement_id=achievement.id, user_id=user_id
    ).first()
    return {
        "achievement_id": achievement.id,
        "team_score": achievement.review_score,
        "individual_score": row.individual_score if row else None,
        "weight_percent": 100.0 if row else None,
        "final_score": (
            round(
                float(achievement.review_score or 0) * 0.5
                + float(row.individual_score or 0) * 0.5,
                2,
            )
            if row and achievement.review_score is not None
            else None
        ),
        "feedback": achievement.review_comment or "",
        "reviewed_at": achievement.reviewed_at.isoformat() if achievement.reviewed_at else "",
    }


def _resolve_achievement_member_score(team_id, user_id):
    detail = _achievement_member_score_detail(team_id, user_id)
    if detail and detail.get("final_score") is not None:
        return round(float(detail["final_score"]), 2)
    return _resolve_achievement_team_score(team_id)

# 获取团队阶段任务分（各任务 review_score 的算术平均，不使用指标点权重）
def _resolve_stage_task_team_score(team_id):
    # 获取团队主题大纲ID
    outline_id = _team_topic_outline_id(team_id)
    # 主题大纲ID不存在
    if outline_id is None:
        return 0.0
    # 获取阶段任务
    tasks = StageTask.query.filter(StageTask.outline_id == int(outline_id)).all()
    # 阶段任务不存在
    if not tasks:
        return 0.0
    total = 0.0
    # 遍历阶段任务
    for task in tasks:
        # 获取任务提交
        sub = TaskSubmission.query.filter_by(task_id=task.id, team_id=team_id).first()
        # 任务提交存在且评分不为空
        if sub and sub.review_score is not None:
            total += float(sub.review_score)
    # 计算平均分
    avg = total / float(len(tasks))
    # 返回阶段任务分
    return round(max(0.0, min(100.0, avg)), 2)


def _stage_task_member_score_rows(team_id, user_id):
    outline_id = _team_topic_outline_id(team_id)
    if outline_id is None:
        return []
    tasks = (
        StageTask.query.filter(StageTask.outline_id == int(outline_id))
        .order_by(StageTask.created_at.asc(), StageTask.id.asc())
        .all()
    )
    rows = []
    for task in tasks:
        submission = TaskSubmission.query.filter_by(task_id=task.id, team_id=team_id).first()
        score_row = None
        if submission:
            score_row = TaskMemberScore.query.filter_by(
                submission_id=submission.id, user_id=user_id
            ).first()
        rows.append(
            {
                "task_id": task.id,
                "task_title": task.title,
                "team_score": submission.review_score if submission else None,
                "individual_score": score_row.individual_score if score_row else None,
                "final_score": score_row.final_score if score_row else None,
                "feedback": submission.feedback if submission else "",
                "reviewed_at": submission.reviewed_at.isoformat() if submission and submission.reviewed_at else "",
            }
        )
    return rows


def _stage_task_team_score_rows(team_id):
    outline_id = _team_topic_outline_id(team_id)
    if outline_id is None:
        return []
    tasks = (
        StageTask.query.filter(StageTask.outline_id == int(outline_id))
        .order_by(StageTask.created_at.asc(), StageTask.id.asc())
        .all()
    )
    rows = []
    for task in tasks:
        submission = TaskSubmission.query.filter_by(task_id=task.id, team_id=team_id).first()
        score = submission.review_score if submission and submission.review_score is not None else None
        rows.append(
            {
                "task_id": task.id,
                "task_title": task.title,
                "score": round(float(score), 2) if score is not None else None,
            }
        )
    return rows


def _resolve_stage_task_member_score(team_id, user_id):
    rows = _stage_task_member_score_rows(team_id, user_id)
    if not rows:
        return 0.0
    total = sum(float(row["final_score"] or 0) for row in rows)
    avg = total / float(len(rows))
    return round(max(0.0, min(100.0, avg)), 2)


def _team_outline_indicators(team_id):
    outline_id = _team_topic_outline_id(team_id)
    if outline_id is None:
        return []
    return (
        IndicatorPoint.query.filter_by(outline_id=int(outline_id))
        .order_by(IndicatorPoint.sort_order, IndicatorPoint.id)
        .all()
    )


def _first_task_indicator(task):
    inds = sorted(task.indicators or [], key=lambda x: (x.sort_order, x.id))
    return inds[0] if inds else None


def _achievement_indicator_id(team_id, achievement, indicators):
    if achievement and achievement.review_indicator_scores_json:
        scores = _parse_indicator_scores_map(achievement.review_indicator_scores_json)
        for key in scores.keys():
            try:
                return int(key)
            except (TypeError, ValueError):
                continue
    if indicators:
        return max(indicators, key=lambda x: (float(x.weight or 0), -int(x.sort_order or 0), -int(x.id))).id
    return None


def _member_indicator_grade(team_id, user_id):
    indicators = _team_outline_indicators(team_id)
    weight_by_id = {int(i.id): float(i.weight or 0) for i in indicators}
    name_by_id = {int(i.id): (i.name or i.indicator_no or str(i.id)) for i in indicators}
    outline_id = _team_topic_outline_id(team_id)
    tasks = []
    if outline_id is not None:
        tasks = (
            StageTask.query.filter(StageTask.outline_id == int(outline_id))
            .order_by(StageTask.created_at.asc(), StageTask.id.asc())
            .all()
        )

    stage_task_scores = []
    stage_scores_by_indicator = defaultdict(list)
    for task in tasks:
        indicator = _first_task_indicator(task)
        indicator_id = int(indicator.id) if indicator else None
        submission = TaskSubmission.query.filter_by(task_id=task.id, team_id=team_id).first()
        score_row = None
        if submission:
            score_row = TaskMemberScore.query.filter_by(
                submission_id=submission.id, user_id=user_id
            ).first()
        score = score_row.final_score if score_row and score_row.final_score is not None else None
        if indicator_id is not None:
            stage_scores_by_indicator[indicator_id].append(float(score or 0))
        stage_task_scores.append(
            {
                "task_id": task.id,
                "task_title": task.title,
                "indicator_id": indicator_id,
                "indicator_name": name_by_id.get(indicator_id, "") if indicator_id else "",
                "indicator_weight": weight_by_id.get(indicator_id, 0.0) if indicator_id else 0.0,
                "score": round(float(score), 2) if score is not None else None,
            }
        )

    stage_total = 0.0
    indicator_stage_scores = []
    for indicator_id, scores in stage_scores_by_indicator.items():
        avg = sum(scores) / float(len(scores)) if scores else 0.0
        weight = weight_by_id.get(indicator_id, 0.0)
        contribution = avg * (weight / 100.0)
        stage_total += contribution
        indicator_stage_scores.append(
            {
                "indicator_id": indicator_id,
                "indicator_name": name_by_id.get(indicator_id, ""),
                "indicator_weight": weight,
                "average_score": round(avg, 2),
                "contribution": round(contribution, 2),
            }
        )

    achievement = Achievement.query.filter_by(team_id=team_id).first()
    achievement_score = _resolve_achievement_member_score(team_id, user_id)
    achievement_indicator_id = _achievement_indicator_id(team_id, achievement, indicators)
    achievement_weight = weight_by_id.get(achievement_indicator_id, 0.0) if achievement_indicator_id else 0.0
    achievement_contribution = float(achievement_score or 0) * (achievement_weight / 100.0)
    total = round(max(0.0, min(100.0, stage_total + achievement_contribution)), 2)
    return {
        "achievement_score": round(float(achievement_score or 0), 2),
        "achievement_indicator_id": achievement_indicator_id,
        "achievement_indicator_name": name_by_id.get(achievement_indicator_id, "") if achievement_indicator_id else "",
        "achievement_indicator_weight": achievement_weight,
        "achievement_contribution": round(achievement_contribution, 2),
        "stage_task_scores": stage_task_scores,
        "indicator_stage_scores": indicator_stage_scores,
        "total_score": total,
        "level": _calc_level(total),
    }


# 更新团队记录
def _upsert_team_record(operator_id, team_id, wa, ws, wp):
    # 获取团队成果审核分
    ach = _resolve_achievement_team_score(team_id)
    # 获取团队阶段任务分
    st = _resolve_stage_task_team_score(team_id)
    # 计算团队总分
    subtotal = _team_subtotal(ach, st, wa, ws)
    # 获取团队记录
    record = GradeRecord.query.filter_by(team_id=team_id).first()
    # 团队记录不存在
    if not record:
        # 创建团队记录
        record = GradeRecord(team_id=team_id)
        db.session.add(record)
    # 更新团队记录
    record.achievement_score = ach
    record.process_score = st
    record.team_weight = wa
    record.stage_task_weight = ws
    record.member_weight = wp
    record.team_score = subtotal
    record.total_score = subtotal
    record.level = _calc_level(subtotal)
    record.graded_by = operator_id
    record.graded_at = datetime.utcnow()
    return record

# 更新团队评分
def upsert_team_grade(
    operator_id,
    team_id,
    team_weight=None,
    member_weight=None,
    stage_task_weight=None,
    achievement_weight=None,
    personal_weight=None,
):
    # 判断是否为教师/管理员
    operator = _must_teacher(operator_id)
    # 获取团队
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if not _teacher_can_access_team(operator, team_id):
        raise BusinessError("无权限操作该团队成绩", 403)
    # 获取团队记录
    existing = GradeRecord.query.filter_by(team_id=team_id).first()
    # 获取成果权重
    aw_in = achievement_weight if achievement_weight is not None else team_weight
    # 获取个人权重
    pw_in = personal_weight if personal_weight is not None else member_weight
    # 获取阶段任务权重
    sw_in = stage_task_weight
    # 旧版仅「团队 + 个人」两维且和为 100：将原团队权重平分给成果与阶段任务
    legacy_two = (
        sw_in is None
        and aw_in is not None
        and pw_in is not None
        and abs(float(aw_in) + float(pw_in) - 100.0) < 0.0001
    )
    # 旧版仅「团队 + 个人」两维且和为 100：将原团队权重平分给成果与阶段任务
    if legacy_two:
        a_try = float(aw_in)
        p_try = float(pw_in)
        resolved_aw = a_try / 2.0
        resolved_sw = a_try / 2.0
        resolved_pw = p_try
    else:
        resolved_aw = _validate_weight(
            aw_in if aw_in is not None else (existing.team_weight if existing else 34),
            "成果审核分权重",
        )
        resolved_sw = _validate_weight(
            sw_in if sw_in is not None else (existing.stage_task_weight if existing else 33),
            "阶段任务分权重",
        )
        resolved_pw = _validate_weight(
            pw_in if pw_in is not None else (existing.member_weight if existing else 33),
            "个人评分权重",
        )

    if round(resolved_aw + resolved_sw + resolved_pw, 6) != 100:
        raise BusinessError("成果权重 + 阶段任务权重 + 个人权重 必须等于 100", 400)
    # 获取团队成果审核分
    ach = _resolve_achievement_team_score(team_id)
    # 获取团队阶段任务分
    st = _resolve_stage_task_team_score(team_id)
    # 更新团队记录
    record = _upsert_team_record(operator_id, team_id, resolved_aw, resolved_sw, resolved_pw)
    # 获取团队成员评分
    member_scores = GradeMemberScore.query.filter_by(team_id=team_id).all()
    # 遍历团队成员评分
    for ms in member_scores:
        indicator_grade = _member_indicator_grade(team_id, ms.user_id)
        # 计算个人总分
        ms.total_score = indicator_grade["total_score"]
        # 计算等级
        ms.level = indicator_grade["level"]

        ms.graded_by = operator_id
        ms.graded_at = datetime.utcnow()
    db.session.commit()
    return record

# 更新团队成员评分
def upsert_member_grade(operator_id, team_id, user_id, personal_score):
    operator = _must_teacher(operator_id)
    team = Team.query.get(team_id)
    if not team:
        raise BusinessError("团队不存在", 404)
    if not _teacher_can_access_team(operator, team_id):
        raise BusinessError("无权限操作该团队成绩", 403)
    member_binding = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not member_binding:
        raise BusinessError("成员不在该团队中", 404)
    # 验证个人评分
    p_score = _validate_score(personal_score, "个人评分")
    # 获取团队记录
    team_record = GradeRecord.query.filter_by(team_id=team_id).first()
    # 获取该成员成果审核分
    ach = _resolve_achievement_member_score(team_id, user_id)
    # 获取该成员阶段任务分
    st = _resolve_stage_task_member_score(team_id, user_id)
    # 团队记录不存在
    if not team_record:
        team_record = _upsert_team_record(operator_id, team_id, 34, 33, 33)
    # 获取团队权重
    wa, ws, wp = _effective_three_weights(team_record)
    indicator_grade = _member_indicator_grade(team_id, user_id)
    # 计算个人总分
    total = indicator_grade["total_score"]
    # 计算等级
    level = indicator_grade["level"]
    # 获取团队成员评分
    member_score = GradeMemberScore.query.filter_by(team_id=team_id, user_id=user_id).first()
    # 团队成员评分不存在
    if not member_score:
        member_score = GradeMemberScore(team_id=team_id, user_id=user_id)
        db.session.add(member_score)
    member_score.personal_score = p_score
    member_score.total_score = total
    member_score.level = level
    member_score.graded_by = operator_id
    member_score.graded_at = datetime.utcnow()
    # 计算团队总分
    team_ach = _resolve_achievement_team_score(team_id)
    team_st = _resolve_stage_task_team_score(team_id)
    subtotal = _team_subtotal(team_ach, team_st, wa, ws)
    # 更新团队记录
    team_record.achievement_score = team_ach
    team_record.process_score = team_st
    team_record.team_score = subtotal
    team_record.total_score = subtotal
    team_record.level = _calc_level(subtotal)
    team_record.graded_by = operator_id
    team_record.graded_at = datetime.utcnow()

    db.session.commit()
    return member_score

# 获取团队评分列表  
def list_team_grades(operator_id, page=1, page_size=5):
    operator = _must_teacher(operator_id)
    teams = Team.query.filter(Team.review_status == "approved").order_by(Team.id.desc()).all()
    rows = []
    # 遍历团队
    for team in teams:
        if not _teacher_can_access_team(operator, team.id):
            continue
        rec = GradeRecord.query.filter_by(team_id=team.id).first()
        team_ach = _resolve_achievement_team_score(team.id)
        st = _resolve_stage_task_team_score(team.id)
        wa, ws, wp = _effective_three_weights(rec)
        members = TeamMember.query.filter_by(team_id=team.id).all()
        for m in members:
            ms = GradeMemberScore.query.filter_by(team_id=team.id, user_id=m.user_id).first()
            indicator_grade = _member_indicator_grade(team.id, m.user_id)
            personal = ms.personal_score if ms else None
            rows.append(
                {
                    "team_id": team.id,
                    "team_name": team.team_name,
                    "user_id": m.user_id,
                    "name": m.user.name if m.user and m.user.name else (m.user.username if m.user else ""),
                    "student_no": m.user.student_no if m.user else "",
                    "achievement_team_score": team_ach,
                    "achievement_member_score": indicator_grade["achievement_score"],
                    "achievement_indicator_id": indicator_grade["achievement_indicator_id"],
                    "achievement_indicator_name": indicator_grade["achievement_indicator_name"],
                    "achievement_indicator_weight": indicator_grade["achievement_indicator_weight"],
                    "stage_task_team_score": st,
                    "stage_task_member_score": _resolve_stage_task_member_score(team.id, m.user_id),
                    "stage_task_scores": indicator_grade["stage_task_scores"],
                    "indicator_stage_scores": indicator_grade["indicator_stage_scores"],
                    "team_weight": wa,
                    "stage_task_weight": ws,
                    "member_weight": wp,
                    "personal_score": personal,
                    "total_score": indicator_grade["total_score"],
                    "level": indicator_grade["level"],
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

# 导出维度
_GRADE_EXPORT_KINDS = frozenset({"team", "class_summary", "course", "personal"})

#按条件 + 权限筛选出“可用于成绩导出”的团队
def _iter_teams_for_grade_export(operator):
    teams = Team.query.filter(Team.review_status == "approved").order_by(Team.id.asc()).all()
    for team in teams:
        if _teacher_can_access_team(operator, team.id):
            yield team

# 用于成绩导出的“团队数据打包函数” ，将一个 team 相关的所有业务数据整合成一个统一结构
def _bundle_for_export_team(team):
    sel = TopicSelection.query.filter_by(team_id=team.id, status="approved").first()
    if not sel:
        sel = TopicSelection.query.filter_by(team_id=team.id, status="pending").first()
    topic = Topic.query.get(sel.topic_id) if sel and sel.topic_id else None
    outline = topic.outline if topic and topic.outline_id else None
    course_name = ""
    if outline:
        course_name = (outline.course_name or outline.title or "").strip()
    topic_title = (topic.title if topic else "") or ""
    teacher_name = ""
    if topic and topic.teacher_id:
        tu = User.query.get(topic.teacher_id)
        if tu:
            teacher_name = (tu.name or tu.username or "").strip()
    members = TeamMember.query.filter_by(team_id=team.id).all()
    class_names = []
    for m in members:
        if m.user and m.user.class_info and m.user.class_info.class_name:
            class_names.append((m.user.class_info.class_name or "").strip())
    class_name = sorted(set(class_names))[0] if class_names else "（未分班）"
    rec = GradeRecord.query.filter_by(team_id=team.id).first()
    ach = _resolve_achievement_team_score(team.id)
    st = _resolve_stage_task_team_score(team.id)
    wa, ws, wp = _effective_three_weights(rec)
    achievement = Achievement.query.filter_by(team_id=team.id).first()
    review_comment = (achievement.review_comment or "").strip() if achievement else ""
    ind_scores = (
        _parse_indicator_scores_map(achievement.review_indicator_scores_json)
        if achievement
        else {}
    )
    return {
        "team": team,
        "topic": topic,
        "outline": outline,
        "course_name": course_name,
        "topic_title": topic_title,
        "teacher_name": teacher_name,
        "class_name": class_name,
        "rec": rec,
        "ach": ach,
        "st": st,
        "wa": wa,
        "ws": ws,
        "wp": wp,
        "achievement": achievement,
        "review_comment": review_comment,
        "ind_scores": ind_scores,
        "members": members,
    }

# 计算某个成员的最终总评分 + 等级
def _member_total_level_from_bundle(b, user_id):
    grade = _member_indicator_grade(b["team"].id, user_id)
    return grade["total_score"], grade["level"]


def _student_no_sort_key(row):
    student_no = str(row.get("学号") or "").strip()
    if student_no.isdigit():
        return (0, int(student_no), student_no)
    return (1, student_no)


def _task_export_columns(rows):
    cols = []
    seen = set()
    for row in rows:
        for task in row.get("_stage_tasks") or []:
            tid = task.get("task_id")
            if tid in seen:
                continue
            seen.add(tid)
            cols.append((tid, task.get("task_title") or f"阶段任务{tid}"))
    return cols


# 将“团队+指标点+成员成绩”展开成导出用的表格行数据
def _indicator_rows_for_bundle(b):
    rows = []
    team = b["team"]
    outline = b["outline"]
    inds = []
    # 存在课程大纲，则读取对应指标点
    if outline:
        inds = (
            IndicatorPoint.query.filter_by(outline_id=outline.id)
            .order_by(IndicatorPoint.sort_order, IndicatorPoint.id)
            .all()
        )
    # 指标点得分映射（indicator_id -> score）
    scores = b["ind_scores"] or {}
    # 指标点得分映射不为空
    if inds:
        for ind in inds:
            sid = str(ind.id)
            raw = scores.get(sid)
            if raw is None:
                raw = scores.get(ind.id)
            score_v = round(float(raw), 2) if raw is not None else ""
            attain = score_v if score_v != "" else ""
            base = {
                "班级": b["class_name"],
                "团队": team.team_name,
                "课题": b["topic_title"],
                "课程": b["course_name"],
                "指标点编号": ind.indicator_no or "",
                "指标点名称": (ind.description or ind.name or "").strip(),
                "指标权重": ind.weight,
                "得分": score_v,
                "达成度(%)": attain,
            }
            rows.append({**{"类型": "团队", "学号": "", "姓名": ""}, **base})
            for m in b["members"]:
                if not m.user:
                    continue
                stu = m.user
                rows.append(
                    {
                        **{
                            "类型": "个人",
                            "学号": (stu.student_no or "").strip(),
                            "姓名": (stu.name or stu.username or "").strip(),
                        },
                        **base,
                    }
                )
    # 指标点得分映射不为空
    elif scores:
        for k, v in scores.items():
            try:
                kid = int(k)
            except (TypeError, ValueError):
                kid = None
            ind = IndicatorPoint.query.get(kid) if kid is not None else None
            score_v = round(float(v), 2) if v is not None and v != "" else ""
            rows.append(
                {
                    "类型": "团队",
                    "学号": "",
                    "姓名": "",
                    "班级": b["class_name"],
                    "团队": team.team_name,
                    "课题": b["topic_title"],
                    "课程": b["course_name"],
                    "指标点编号": ind.indicator_no if ind else str(kid),
                    "指标点名称": ((ind.description or ind.name) if ind else f"指标点ID{kid}"),
                    "指标权重": ind.weight if ind else "",
                    "得分": score_v,
                    "达成度(%)": score_v if score_v != "" else "",
                }
            )
    # 成果存在且评分不为空
    elif b["achievement"] and b["achievement"].review_score is not None:
        rows.append(
            {
                "类型": "团队",
                "学号": "",
                "姓名": "",
                "班级": b["class_name"],
                "团队": team.team_name,
                "课题": b["topic_title"],
                "课程": b["course_name"],
                "指标点编号": "",
                "指标点名称": "（未分项，仅总评）",
                "指标权重": "",
                "得分": float(b["achievement"].review_score or 0),
                "达成度(%)": round(float(b["achievement"].review_score or 0), 2),
            }
        )
    return rows

# 多维度导出成绩：团队 / 班级汇总 / 课程汇总 / 指标明细
def export_grades_dimension_excel(operator_id, kind):
    if kind not in _GRADE_EXPORT_KINDS:
        raise BusinessError("无效的导出维度", 400)
    operator = _must_teacher(operator_id)
    if operator.role == "teacher" and not operator.class_id:
        raise BusinessError("未绑定班级，无法导出本班成绩", 403)

    bundles = [_bundle_for_export_team(t) for t in _iter_teams_for_grade_export(operator)]
    # 团队成绩表
    if kind == "team":
        rows = []
        for b in bundles:
            team = b["team"]
            row = {
                "班级": b["class_name"],
                "团队名": team.team_name,
                "课题": b["topic_title"] or "（无课题）",
                "成果分": _resolve_achievement_team_score(team.id),
                "_stage_tasks": _stage_task_team_score_rows(team.id),
            }
            rows.append(row)
        task_cols = _task_export_columns(rows)
        for row in rows:
            task_map = {item.get("task_id"): item.get("score") for item in row.get("_stage_tasks") or []}
            for tid, title in task_cols:
                row[title] = task_map.get(tid, "")
            row.pop("_stage_tasks", None)
        cols = ["班级", "团队名", "课题"] + [title for _, title in task_cols] + ["成果分"]
        df = pd.DataFrame(rows, columns=cols)
        sheet = "团队成绩表"
    # 个人成绩表
    elif kind == "personal":
        rows = []
        for b in bundles:
            team = b["team"]
            for m in b["members"]:
                if not m.user:
                    continue
                grade = _member_indicator_grade(team.id, m.user_id)
                rows.append(
                    {
                        "学号": (m.user.student_no or "").strip(),
                        "姓名": (m.user.name or m.user.username or "").strip(),
                        "团队名": team.team_name,
                        "成果分": grade["achievement_score"],
                        "综合分": grade["total_score"],
                        "等级": grade["level"] or "",
                        "_stage_tasks": grade["stage_task_scores"],
                    }
                )
        rows.sort(key=_student_no_sort_key)
        task_cols = _task_export_columns(rows)
        for row in rows:
            task_map = {item.get("task_id"): item.get("score") for item in row.get("_stage_tasks") or []}
            for tid, title in task_cols:
                row[title] = task_map.get(tid, "")
            row.pop("_stage_tasks", None)
        cols = ["学号", "姓名", "团队名"] + [title for _, title in task_cols] + ["成果分", "综合分", "等级"]
        df = pd.DataFrame(rows, columns=cols)
        sheet = "个人成绩表"
    # 班级汇总成绩表
    elif kind == "class_summary":
        agg = defaultdict(lambda: {"team_ids": set(), "team_names": [], "scores": [], "levels": []})
        for b in bundles:
            key = (b["class_name"], b["topic_title"] or "（无课题）")
            tid = b["team"].id
            if tid not in agg[key]["team_ids"]:
                agg[key]["team_ids"].add(tid)
                tn = (b["team"].team_name or "").strip() or f"团队{tid}"
                agg[key]["team_names"].append(tn)
            for m in b["members"]:
                if not m.user:
                    continue
                tot, lvl = _member_total_level_from_bundle(b, m.user_id)
                if tot is not None:
                    agg[key]["scores"].append(float(tot))
                    agg[key]["levels"].append(lvl)
        rows = []
        for (cls_name, top_title), v in sorted(agg.items(), key=lambda x: (x[0][0], x[0][1])):
            scores = v["scores"]
            levels = v["levels"]
            n = len(scores)
            avg = round(sum(scores) / n, 2) if n else ""
            hi = round(max(scores), 2) if n else ""
            lo = round(min(scores), 2) if n else ""
            def rate(lv):
                return round(100.0 * sum(1 for x in levels if x == lv) / n, 1) if n else ""

            rows.append(
                {
                    "班级": cls_name,
                    "课题": top_title,
                    "团队名": "、".join(v["team_names"]) if v.get("team_names") else "",
                    "团队数": len(v["team_ids"]),
                    "有成绩人数": n,
                    "平均分": avg,
                    "最高分": hi,
                    "最低分": lo,
                    "优秀率(%)": rate("优秀"),
                    "良好率(%)": rate("良好"),
                    "中等率(%)": rate("中等"),
                    "及格率(%)": rate("及格"),
                    "不及格率(%)": rate("不及格"),
                }
            )
        cols = [
            "班级",
            "课题",
            "团队名",
            "团队数",
            "有成绩人数",
            "平均分",
            "最高分",
            "最低分",
            "优秀率(%)",
            "良好率(%)",
            "中等率(%)",
            "及格率(%)",
            "不及格率(%)",
        ]
        df = pd.DataFrame(rows, columns=cols)
        sheet = "班级成绩汇总"
    # 课程汇总成绩表
    elif kind == "course":
        agg = defaultdict(lambda: {"team_ids": set(), "team_names": [], "scores": [], "levels": []})
        for b in bundles:
            cname = b["course_name"] or "（未关联课程）"
            key = (cname, b["topic_title"] or "（无课题）", b["teacher_name"])
            tid = b["team"].id
            if tid not in agg[key]["team_ids"]:
                agg[key]["team_ids"].add(tid)
                tn = (b["team"].team_name or "").strip() or f"团队{tid}"
                agg[key]["team_names"].append(tn)
            for m in b["members"]:
                if not m.user:
                    continue
                tot, lvl = _member_total_level_from_bundle(b, m.user_id)
                if tot is not None:
                    agg[key]["scores"].append(float(tot))
                    agg[key]["levels"].append(lvl)
        order_lv = ["优秀", "良好", "中等", "及格", "不及格"]
        rows = []
        for (cname, top_title, teacher_name), v in sorted(agg.items(), key=lambda x: (x[0][0], x[0][1])):
            scores = v["scores"]
            levels = v["levels"]
            n = len(scores)
            avg = round(sum(scores) / n, 2) if n else ""
            parts = []
            for lv in order_lv:
                c = sum(1 for x in levels if x == lv)
                if c:
                    parts.append(f"{lv}{c}人")
            dist = "、".join(parts) if parts else ""
            rows.append(
                {
                    "课程": cname,
                    "课题": top_title,
                    "团队名": "、".join(v["team_names"]) if v.get("team_names") else "",
                    "指导教师": teacher_name,
                    "团队数": len(v["team_ids"]),
                    "有成绩人数": n,
                    "平均分": avg,
                    "成绩分布": dist,
                }
            )
        cols = ["课程", "课题", "团队名", "指导教师", "团队数", "有成绩人数", "平均分", "成绩分布"]
        df = pd.DataFrame(rows, columns=cols)
        sheet = "按课程成绩"

    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=sheet[:31], index=False)
    buf.seek(0)
    scope = "all" if operator.role == "admin" else "class"
    fname = f"实训成绩_{sheet}_{scope}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.xlsx"
    return buf, fname

# 重算所有成绩
def recalculate_all_grades(operator_id):
    operator = _must_teacher(operator_id)
    records = GradeRecord.query.all()
    if operator.role == "teacher":
        if not operator.class_id:
            raise BusinessError("未绑定班级，无法重算成绩", 403)
        records = [r for r in records if _teacher_can_access_team(operator, r.team_id)]
    for rec in records:
        wa, ws, wp = _effective_three_weights(rec)
        rec.team_weight = wa
        rec.stage_task_weight = ws
        rec.member_weight = wp
        ach = _resolve_achievement_team_score(rec.team_id)
        st = _resolve_stage_task_team_score(rec.team_id)
        subtotal = _team_subtotal(ach, st, wa, ws)
        rec.achievement_score = ach
        rec.process_score = st
        rec.team_score = subtotal
        rec.total_score = subtotal
        rec.level = _calc_level(subtotal)
        member_scores = GradeMemberScore.query.filter_by(team_id=rec.team_id).all()
        for ms in member_scores:
            indicator_grade = _member_indicator_grade(rec.team_id, ms.user_id)
            ms.total_score = indicator_grade["total_score"]
            ms.level = indicator_grade["level"]
            ms.graded_by = operator_id
            ms.graded_at = datetime.utcnow()
        rec.graded_by = operator_id
        rec.graded_at = datetime.utcnow()
    db.session.commit()
    return {"count": len(records)}


# 导出个人成绩
def my_grade(student_id):
    binding = TeamMember.query.filter_by(user_id=student_id).first()
    if not binding:
        return None
    team_rec = GradeRecord.query.filter_by(team_id=binding.team_id).first()
    team_ach = _resolve_achievement_team_score(binding.team_id)
    ach = _resolve_achievement_member_score(binding.team_id, student_id)
    achievement_detail = _achievement_member_score_detail(binding.team_id, student_id)
    team_st = _resolve_stage_task_team_score(binding.team_id)
    st = _resolve_stage_task_member_score(binding.team_id, student_id)
    stage_task_details = _stage_task_member_score_rows(binding.team_id, student_id)
    indicator_grade = _member_indicator_grade(binding.team_id, student_id)
    wa, ws, wp = _effective_three_weights(team_rec)
    subtotal = _team_subtotal(team_ach, team_st, wa, ws)
    member_rec = GradeMemberScore.query.filter_by(team_id=binding.team_id, user_id=student_id).first()
    has_task_score = any(row.get("final_score") is not None for row in stage_task_details)
    has_achievement_score = bool(achievement_detail and achievement_detail.get("final_score") is not None)
    if not team_rec and not member_rec and not has_task_score and not has_achievement_score:
        return None
    team = Team.query.get(binding.team_id)
    data = team_rec.to_dict() if team_rec else {"team_id": binding.team_id}
    data.pop("team_score", None)
    data["achievement_score"] = ach
    data["achievement_team_score"] = team_ach
    data["achievement_detail"] = achievement_detail
    data["process_score"] = st
    data["stage_task_team_score"] = team_st
    data["stage_task_details"] = stage_task_details
    data["stage_task_scores"] = indicator_grade["stage_task_scores"]
    data["indicator_stage_scores"] = indicator_grade["indicator_stage_scores"]
    data["team_weight"] = wa
    data["stage_task_weight"] = ws
    data["member_weight"] = wp
    data["personal_score"] = member_rec.personal_score if member_rec else None
    data["total_score"] = indicator_grade["total_score"]
    data["level"] = indicator_grade["level"]
    data["team_name"] = team.team_name if team else ""
    return data
