"""签到：签到规则、签到记录、签到统计等业务逻辑。"""
import io
from datetime import datetime, timedelta

import pandas as pd

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.attendance import AttendanceRecord, AttendanceRule
from app.models.user import User

# 判断是否有权限管理签到规则
def _assert_can_manage_attendance_rule(operator, rule):
    if not operator or operator.role != "teacher":
        raise BusinessError("无权限操作签到规则", 403)
    if not rule:
        raise BusinessError("签到规则不存在", 404)
    if rule.created_by != operator.id:
        raise BusinessError("仅可编辑或删除本人创建的签到规则", 403)

# 格式化每日截止时间
def _normalize_daily_deadline(raw):
    s = (raw or "").strip()
    if len(s) >= 8 and s.count(":") >= 2:
        s = s[:5]
    return s


# 签到地点比对：去首尾空白、连续空白压成单空格，须与规则配置一致
def _normalize_checkin_location(text):
    return " ".join((text or "").strip().split())


def _normalize_checkin_code(text):
    return (text or "").strip()


# 判断签到规则是否可见
def _rule_visible_to_student(rule, student):
    # 获取签到规则创建者
    creator = User.query.get(rule.created_by) if rule.created_by else None
    # 签到规则创建者不存在
    if not creator:
        return False
    # 签到规则创建者角色是管理员
    if creator.role == "admin":
        return False
    # 签到规则创建者角色不是教师
    if creator.role != "teacher":
        return False
    # 签到规则创建者班级ID为空或学生班级ID为空
    if not creator.class_id or not student.class_id:
        return False
    # 签到规则创建者班级ID等于学生班级ID
    return creator.class_id == student.class_id

# 获取规则有效期内落在统计区间的每一天
def _rule_active_days_strings(rule, win_start, win_end):
    try:
        # 获取签到规则起始日期
        rs = datetime.strptime((rule.start_date or "").strip(), "%Y-%m-%d").date()
        # 获取签到规则结束日期
        re = datetime.strptime((rule.end_date or "").strip(), "%Y-%m-%d").date()
    # 日期格式错误
    except ValueError:
        return []
    # 获取规则有效期内落在统计区间的每一天
    eff_start = max(rs, win_start)
    eff_end = min(re, win_end)
    if eff_start > eff_end:
        return []
    days = []
    cur = eff_start
    # 遍历规则有效期内落在统计区间的每一天
    while cur <= eff_end:
        days.append(cur.isoformat())
        cur += timedelta(days=1)
    return days

# 获取应签班级学生列表
def _eligible_students_for_attendance_rule(rule):
    # 获取签到规则创建者
    creator = User.query.get(rule.created_by) if rule.created_by else None
    # 签到规则创建者不存在或签到规则创建者角色不是教师或签到规则创建者班级ID为空
    if not creator or creator.role != "teacher" or not creator.class_id:
        return []
    return User.query.filter_by(role="student", class_id=creator.class_id).all()

# 获取应签班级学生列表
def _build_expected_attendance_slots(relevant_rules, win_start, win_end):
    # 获取应签班级学生列表
    slots = set()
    # 遍历签到规则列表
    for rule in relevant_rules:
        # 获取规则有效期内落在统计区间的每一天
        days = _rule_active_days_strings(rule, win_start, win_end)
        # 规则有效期内落在统计区间的每一天为空，则跳过
        if not days:
            continue
        # 获取应签班级学生列表
        students = _eligible_students_for_attendance_rule(rule)
        # 遍历应签班级学生列表
        for stu in students:
            # 遍历规则有效期内落在统计区间的每一天
            for day in days:
                slots.add((stu.id, rule.id, day))
    return slots


# 获取教师签到规则
def _teacher_rules_for_stats(operator):
    if operator.role != "teacher":
        return []
    return AttendanceRule.query.filter_by(created_by=operator.id).all()

# 获取教师签到规则
def _filter_records_for_rule_based_stats(operator, records, relevant_rules):
    # 获取签到规则ID集合
    rule_ids = {r.id for r in relevant_rules}
    # 创建签到记录列表
    out = []
    # 遍历签到记录列表
    for rec in records:
        # 签到记录ID不在签到规则ID集合内，则跳过
        if rec.rule_id not in rule_ids:
            continue
        # 获取签到规则
        rule = AttendanceRule.query.get(rec.rule_id)
        # 签到规则不存在，则跳过
        if not rule:
            continue
        # 获取签到规则创建者
        creator = User.query.get(rule.created_by)
        # 签到规则创建者不存在或签到规则创建者角色不是教师或签到规则创建者班级ID为空，则跳过
        if not creator or creator.role != "teacher" or not creator.class_id:
            continue
        # 用户角色是教师且签到规则创建者ID不等于当前用户ID，则跳过
        if operator.role == "teacher" and creator.id != operator.id:
            continue
        # 获取学生
        stu = User.query.get(rec.student_id)
        # 学生不存在或学生角色不是学生，则跳过
        if not stu or stu.role != "student":
            continue
        # 学生班级ID不等于签到规则创建者班级ID，则跳过
        if stu.class_id != creator.class_id:
            continue
        out.append(rec)
    return out


# 创建签到规则
def create_attendance_rule(operator_id, payload):
    user = User.query.get(operator_id)
    if not user or user.role != "teacher":
        raise BusinessError("仅教师可配置签到规则", 403)
    # 获取标题
    title = (payload.get("title") or "").strip()
    # 获取地点
    location = (payload.get("location") or "").strip()
    checkin_code = _normalize_checkin_code(payload.get("checkin_code"))
    # 获取起始日期
    start_date = (payload.get("start_date") or "").strip()
    # 获取结束日期
    end_date = (payload.get("end_date") or "").strip()
    # 获取每日截止时间
    daily_deadline = (payload.get("daily_deadline") or "").strip()
    if not title:
        raise BusinessError("签到标题不能为空", 400)
    if not start_date or not end_date:
        raise BusinessError("请设置签到起止日期", 400)
    if not location:
        raise BusinessError("签到地点不能为空", 400)
    if not checkin_code:
        raise BusinessError("签到码不能为空", 400)
    if not daily_deadline:
        raise BusinessError("请设置每日签到截止时间", 400)
    # 格式化每日截止时间
    daily_deadline = _normalize_daily_deadline(daily_deadline)
    try:
        start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
    except Exception:
        raise BusinessError("日期格式错误，请使用YYYY-MM-DD", 400)
    if end_date_obj < start_date_obj:
        raise BusinessError("结束日期必须晚于或等于开始日期", 400)
    try:
        datetime.strptime(daily_deadline, "%H:%M")
    except Exception:
        raise BusinessError("每日截止时间格式错误，请使用HH:MM", 400)
    # 创建签到规则
    item = AttendanceRule(
        title=title,
        start_date=start_date,
        end_date=end_date,
        daily_deadline=daily_deadline,
        location=location,
        checkin_code=checkin_code,
        created_by=operator_id,
    )
    db.session.add(item)
    db.session.commit()
    return item

# 更新签到规则
def update_attendance_rule(operator_id, rule_id, payload):
    operator = User.query.get(operator_id)
    if not operator or operator.role != "teacher":
        raise BusinessError("仅教师可修改签到规则", 403)
    rule = AttendanceRule.query.get(rule_id)
    _assert_can_manage_attendance_rule(operator, rule)

    title = (payload.get("title") if payload.get("title") is not None else rule.title).strip()
    location = (payload.get("location") if payload.get("location") is not None else rule.location).strip()
    checkin_code_raw = payload.get("checkin_code") if payload.get("checkin_code") is not None else rule.checkin_code
    checkin_code = _normalize_checkin_code(checkin_code_raw)
    start_date = (payload.get("start_date") or rule.start_date or "").strip()
    end_date = (payload.get("end_date") or rule.end_date or "").strip()
    daily_raw = payload.get("daily_deadline") if payload.get("daily_deadline") is not None else rule.daily_deadline
    daily_deadline = _normalize_daily_deadline(daily_raw)

    if not title:
        raise BusinessError("签到标题不能为空", 400)
    if not start_date or not end_date:
        raise BusinessError("请设置签到起止日期", 400)
    if not location:
        raise BusinessError("签到地点不能为空", 400)
    if not checkin_code:
        raise BusinessError("签到码不能为空", 400)
    if not daily_deadline:
        raise BusinessError("请设置每日签到截止时间", 400)
    try:
        start_date_obj = datetime.strptime(start_date, "%Y-%m-%d").date()
        end_date_obj = datetime.strptime(end_date, "%Y-%m-%d").date()
    except Exception:
        raise BusinessError("日期格式错误，请使用YYYY-MM-DD", 400)
    if end_date_obj < start_date_obj:
        raise BusinessError("结束日期必须晚于或等于开始日期", 400)
    try:
        datetime.strptime(daily_deadline, "%H:%M")
    except Exception:
        raise BusinessError("每日截止时间格式错误，请使用HH:MM", 400)

    rule.title = title
    rule.location = location
    rule.start_date = start_date
    rule.end_date = end_date
    rule.daily_deadline = daily_deadline
    rule.checkin_code = checkin_code
    db.session.commit()
    return rule

# 删除签到规则
def delete_attendance_rule(operator_id, rule_id):
    operator = User.query.get(operator_id)
    if not operator or operator.role != "teacher":
        raise BusinessError("仅教师可删除签到规则", 403)
    rule = AttendanceRule.query.get(rule_id)
    _assert_can_manage_attendance_rule(operator, rule)
    AttendanceRecord.query.filter_by(rule_id=rule.id).delete()
    db.session.delete(rule)
    db.session.commit()


# 获取教师签到规则
def list_rules_for_teacher(operator_id):
    # 获取用户
    user = User.query.get(operator_id)
    # 用户不存在或用户角色不是教师
    if not user or user.role != "teacher":
        raise BusinessError("无权查看签到规则", 403)
    # 获取签到规则
    query = AttendanceRule.query.filter_by(created_by=user.id)
    # 获取签到规则列表
    rows = query.order_by(AttendanceRule.id.desc()).all()
    # 返回签到规则列表
    return [r.to_dict() for r in rows]

# 获取学生签到规则
def list_rules_for_student(student_id):
    # 获取学生
    student = User.query.get(student_id)
    # 学生不存在或学生角色不是学生
    if not student or student.role != "student":
        raise BusinessError("仅学生可查看签到规则", 403)
    # 获取签到规则列表
    rows = AttendanceRule.query.order_by(AttendanceRule.id.desc()).all()
    # 创建签到规则列表
    data = []
    # 获取今天日期
    today = datetime.utcnow().date()
    # 遍历签到规则列表
    for row in rows:
        # 签到规则不可见
        if not _rule_visible_to_student(row, student):
            continue
        # 创建签到规则字典
        item = row.to_dict(include_code=False)
        # 获取签到规则起始日期
        start_date_obj = datetime.strptime(row.start_date, "%Y-%m-%d").date()
        # 获取签到规则结束日期
        end_date_obj = datetime.strptime(row.end_date, "%Y-%m-%d").date()
        # 判断签到规则是否在当前日期范围内
        item["is_in_date_range"] = start_date_obj <= today <= end_date_obj
        # 获取今天日期字符串
        today_str = today.isoformat()
        # 获取签到记录
        record = AttendanceRecord.query.filter_by(
            rule_id=row.id, student_id=student_id, checkin_day=today_str
        ).first()
        # 设置签到记录是否已签到
        item["checked_in"] = bool(record)
        # 设置签到记录
        item["record"] = record.to_dict() if record else None
        data.append(item)
    # 返回签到规则列表
    return data

# 学生签到
def student_checkin(student_id, rule_id, checkin_code):
    # 获取学生
    user = User.query.get(student_id)
    # 学生不存在或学生角色不是学生
    if not user or user.role != "student":
        raise BusinessError("仅学生可签到", 403)
    # 获取签到规则
    rule = AttendanceRule.query.get(rule_id)
    if not rule:
        raise BusinessError("签到规则不存在", 404)
    if not _rule_visible_to_student(rule, user):
        raise BusinessError("仅可签到本班教师发布的规则", 403)
    # 获取当前时间
    now = datetime.utcnow()
    # 获取当前日期
    today = now.date()
    # 获取今天日期字符串
    today_str = today.isoformat()
    # 获取签到记录
    existed = AttendanceRecord.query.filter_by(
        rule_id=rule_id, student_id=student_id, checkin_day=today_str
    ).first()
    if existed:
        raise BusinessError("今日已签到，无需重复操作", 400)
    # 获取签到规则起始日期
    start_date_obj = datetime.strptime(rule.start_date, "%Y-%m-%d").date()
    # 获取签到规则结束日期
    end_date_obj = datetime.strptime(rule.end_date, "%Y-%m-%d").date()
    # 判断当前日期是否在签到日期范围内
    if today < start_date_obj or today > end_date_obj:
        raise BusinessError("当前不在签到日期范围内", 400)
    # 获取每日截止时间
    deadline_time = datetime.strptime(rule.daily_deadline, "%H:%M").time()
    # 获取每日截止时间日期时间对象
    deadline_dt = datetime.combine(today, deadline_time)
    # 判断当前时间是否超过每日截止时间
    if now > deadline_dt:
        raise BusinessError("今日签到已截止", 400)
    required_code = _normalize_checkin_code(rule.checkin_code)
    submitted_code = _normalize_checkin_code(checkin_code)
    if not submitted_code:
        raise BusinessError("请填写签到码", 400)
    if submitted_code != required_code:
        raise BusinessError("签到码不正确，请确认后再试", 400)
    # 创建签到记录
    record = AttendanceRecord(
        rule_id=rule_id,
        student_id=student_id,
        checkin_day=today_str,
        checkin_time=now,
        checkin_location=_normalize_checkin_location(rule.location),
    )
    # 添加签到记录
    db.session.add(record)
    # 提交事务
    db.session.commit()
    # 返回签到记录
    return record

# 获取教师签到记录
def list_rule_records(operator_id, rule_id):
    # 获取用户
    user = User.query.get(operator_id)
    # 用户不存在或用户角色不是教师
    if not user or user.role != "teacher":
        raise BusinessError("无权查看签到记录", 403)
    # 获取签到规则
    rule = AttendanceRule.query.get(rule_id)
    if not rule:
        raise BusinessError("签到规则不存在", 404)
    # 判断是否有权限管理签到规则
    _assert_can_manage_attendance_rule(user, rule)
    # 获取签到记录列表
    rows = AttendanceRecord.query.filter_by(rule_id=rule_id).order_by(AttendanceRecord.id.desc()).all()
    # 创建签到记录列表
    result = []
    # 遍历签到记录列表
    for row in rows:
        # 创建签到记录字典
        item = row.to_dict()
        # 获取学生
        stu = User.query.get(row.student_id)
        # 设置学生姓名
        item["student_name"] = (stu.name or stu.username) if stu else ""
        # 设置学生学号
        item["student_no"] = stu.student_no if stu else ""
        # 添加签到记录字典到结果列表
        result.append(item)
    # 返回签到记录列表
    return result

# 获取签到统计
def attendance_stats(operator_id, period="day", anchor_date=""):
    # 获取用户
    user = User.query.get(operator_id)
    # 用户不存在或用户角色不是教师
    if not user or user.role != "teacher":
        raise BusinessError("无权查看签到统计", 403)
    # 周期不是日、周、月，则设置为日
    if period not in {"day", "week", "month"}:
        period = "day"
    # 获取基准日期
    base = datetime.strptime(anchor_date, "%Y-%m-%d").date() if anchor_date else datetime.utcnow().date()
    # 周期是日
    if period == "day":
        start_day = base
        end_day = base
    # 周期是周
    elif period == "week":
        start_day = base - timedelta(days=base.weekday())
        end_day = start_day + timedelta(days=6)
    # 周期是月
    else:
        start_day = base.replace(day=1)
        # 开始日期是12月，则设置结束日期为明年1月1日
        if start_day.month == 12:
            next_month = start_day.replace(year=start_day.year + 1, month=1, day=1)
        # 否则设置结束日期为下个月1日
        else:
            next_month = start_day.replace(month=start_day.month + 1, day=1)
        end_day = next_month - timedelta(days=1)
    # 获取开始日期字符串
    start_text = start_day.isoformat()
    # 获取结束日期字符串
    end_text = end_day.isoformat()
    # 获取教师签到规则
    relevant_rules = _teacher_rules_for_stats(user)
    # 获取签到规则ID集合
    rule_ids_allowed = {r.id for r in relevant_rules}
    # 没有签到规则，则设置签到记录列表为空
    if not rule_ids_allowed:
        records_raw = []
    else:
        # 获取签到记录列表
        records_raw = (
            AttendanceRecord.query.filter(AttendanceRecord.checkin_day >= start_text)
            .filter(AttendanceRecord.checkin_day <= end_text)
            .filter(AttendanceRecord.rule_id.in_(rule_ids_allowed))
            .order_by(AttendanceRecord.checkin_day.asc(), AttendanceRecord.id.asc())
            .all()
        )
    # 过滤签到记录
    records = _filter_records_for_rule_based_stats(user, records_raw, relevant_rules)

    expected_slots = _build_expected_attendance_slots(relevant_rules, start_day, end_day)
    signed_slot_keys = {(r.student_id, r.rule_id, r.checkin_day) for r in records}
    completed_slots = expected_slots & signed_slot_keys
    missing_slots = expected_slots - signed_slot_keys
    students_with_expected = {sid for sid, _rid, _day in expected_slots}
    unsigned_student_ids = {sid for sid, _rid, _day in missing_slots}
    fully_signed_student_ids = students_with_expected - unsigned_student_ids

    # 获取已签到学生ID集合
    signed_at_least_once = {r.student_id for r in records}

    # 获取签到规则数量
    rule_count_overlap = sum(
        1 for rule in relevant_rules if _rule_active_days_strings(rule, start_day, end_day)
    )

    daily_counts = {}
    for r in records:
        daily_counts[r.checkin_day] = daily_counts.get(r.checkin_day, 0) + 1
    
    # 获取学生信息
    def _user_row(sid):
        st = User.query.get(sid)
        if not st:
            return None
        return {
            "student_id": sid,
            "student_no": st.student_no or "",
            "student_name": st.name or st.username or "",
        }
    # 获取已签到学生列表
    signed_students_list = sorted(
        (_user_row(s) for s in fully_signed_student_ids),
        key=lambda x: ((x["student_no"] if x else ""), x["student_id"] if x else 0),
    )
    signed_students_list = [x for x in signed_students_list if x]
    # 获取未签到学生列表
    unsigned_students_list = sorted(
        (_user_row(s) for s in unsigned_student_ids),
        key=lambda x: ((x["student_no"] if x else ""), x["student_id"] if x else 0),
    )
    unsigned_students_list = [x for x in unsigned_students_list if x]
    # 获取应签学生数量
    expected_count = len(expected_slots)
    # 获取已签到学生数量
    completed_expected_count = len(completed_slots)
    # 获取签到率
    rate = round(100.0 * completed_expected_count / expected_count, 1) if expected_count > 0 else None
    # 返回签到统计
    return {
        "period": period,
        "start_date": start_text,
        "end_date": end_text,
        "total_records": len(records),
        "unique_students": len(signed_at_least_once),
        "unsigned_students_count": len(unsigned_student_ids),
        "rule_count": rule_count_overlap,
        "expected_slot_count": expected_count,
        "completed_expected_count": completed_expected_count,
        "missing_expected_count": len(missing_slots),
        "attendance_rate_percent": rate,
        "daily_counts": [{"date": d, "count": c} for d, c in sorted(daily_counts.items())],
        # 已签：区间内所有规则应签字段均补齐的学生（全勤）
        "signed_students": signed_students_list,
        # 未签：至少缺一次规则应签字段的学生（含同一天多规则的缺漏）
        "unsigned_students": unsigned_students_list,
    }


def _resolve_attendance_stats_window(period, anchor_date):
    if period not in {"day", "week", "month"}:
        period = "day"
    base = datetime.strptime(anchor_date, "%Y-%m-%d").date() if anchor_date else datetime.utcnow().date()
    if period == "day":
        start_day = base
        end_day = base
    elif period == "week":
        start_day = base - timedelta(days=base.weekday())
        end_day = start_day + timedelta(days=6)
    else:
        start_day = base.replace(day=1)
        if start_day.month == 12:
            next_month = start_day.replace(year=start_day.year + 1, month=1, day=1)
        else:
            next_month = start_day.replace(month=start_day.month + 1, day=1)
        end_day = next_month - timedelta(days=1)
    return start_day, end_day


def _iter_date_strings(start_day, end_day):
    dates = []
    cur = start_day
    while cur <= end_day:
        dates.append(cur.isoformat())
        cur += timedelta(days=1)
    return dates


def _class_students_for_teacher(teacher):
    if not teacher or teacher.role != "teacher" or not teacher.class_id:
        return []
    return (
        User.query.filter_by(role="student", class_id=teacher.class_id)
        .order_by(User.student_no.asc(), User.id.asc())
        .all()
    )


def _student_day_attendance_status(expected_slots, signed_slot_keys, student_id, day):
    day_slots = {(sid, rid, d) for sid, rid, d in expected_slots if sid == student_id and d == day}
    if not day_slots:
        return "—"
    if day_slots.issubset(signed_slot_keys):
        return "已签"
    return "未签"


def export_attendance_stats_excel(operator_id, period="day", anchor_date=""):
    user = User.query.get(operator_id)
    if not user or user.role != "teacher":
        raise BusinessError("无权导出签到统计", 403)

    start_day, end_day = _resolve_attendance_stats_window(period, anchor_date)
    start_text = start_day.isoformat()
    end_text = end_day.isoformat()
    date_columns = _iter_date_strings(start_day, end_day)

    relevant_rules = _teacher_rules_for_stats(user)
    rule_ids_allowed = {r.id for r in relevant_rules}
    if not rule_ids_allowed:
        records_raw = []
    else:
        records_raw = (
            AttendanceRecord.query.filter(AttendanceRecord.checkin_day >= start_text)
            .filter(AttendanceRecord.checkin_day <= end_text)
            .filter(AttendanceRecord.rule_id.in_(rule_ids_allowed))
            .order_by(AttendanceRecord.checkin_day.asc(), AttendanceRecord.id.asc())
            .all()
        )
    records = _filter_records_for_rule_based_stats(user, records_raw, relevant_rules)
    expected_slots = _build_expected_attendance_slots(relevant_rules, start_day, end_day)
    signed_slot_keys = {(r.student_id, r.rule_id, r.checkin_day) for r in records}

    students = _class_students_for_teacher(user)
    rows = [
        ["开始日期", start_text, "结束日期", end_text],
        ["学号", "姓名", *date_columns],
    ]

    daily_signed_counts = {day: 0 for day in date_columns}
    for student in students:
        row = [student.student_no or "", student.name or student.username or ""]
        for day in date_columns:
            status = _student_day_attendance_status(
                expected_slots, signed_slot_keys, student.id, day
            )
            row.append(status)
            if status == "已签":
                daily_signed_counts[day] += 1
        rows.append(row)

    rows.append(["统计签到人数", "", *[daily_signed_counts[day] for day in date_columns]])

    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, header=False, engine="openpyxl")
    buf.seek(0)
    filename = f"attendance_stats_{start_text}_{end_text}.xlsx"
    return buf, filename
