"""考勤：签到规则、签到记录、统计等 REST 入口，业务在 attendance_service。"""
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity

from app.common.decorators import role_required
from app.common.response import success
from app.services.attendance_service import (
    attendance_stats,
    create_attendance_rule,
    delete_attendance_rule,
    export_attendance_stats_excel,
    list_rule_records,
    list_rules_for_student,
    list_rules_for_teacher,
    student_checkin,
    update_attendance_rule,
)

attendance_bp = Blueprint("attendance", __name__, url_prefix="/api/attendance")

# 创建签到规则
@attendance_bp.post("/rules")
@role_required("teacher")
def create_rule_api():
    user_id = int(get_jwt_identity())
    item = create_attendance_rule(user_id, request.get_json(silent=True) or {})
    return success("签到规则创建成功", item.to_dict())

# 获取签到规则
@attendance_bp.get("/rules")
@role_required("teacher")
def list_rule_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_rules_for_teacher(user_id))


# 修改签到规则
@attendance_bp.put("/rules/<int:rule_id>")
@role_required("teacher")
def update_rule_api(rule_id):
    user_id = int(get_jwt_identity())
    item = update_attendance_rule(user_id, rule_id, request.get_json(silent=True) or {})
    return success("签到规则已更新", item.to_dict())


# 删除签到规则
@attendance_bp.delete("/rules/<int:rule_id>")
@role_required("teacher")
def delete_rule_api(rule_id):
    user_id = int(get_jwt_identity())
    delete_attendance_rule(user_id, rule_id)
    return success("签到规则已删除")


# 获取学生签到规则
@attendance_bp.get("/rules/student")
@role_required("student")
def list_rule_student_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_rules_for_student(user_id))

# 学生签到
@attendance_bp.post("/rules/<int:rule_id>/checkin")
@role_required("student")
def checkin_api(rule_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    item = student_checkin(user_id, rule_id, body.get("checkin_code", ""))
    return success("签到成功", item.to_dict())

# 获取签到记录
@attendance_bp.get("/rules/<int:rule_id>/records")
@role_required("teacher")
def rule_records_api(rule_id):
    user_id = int(get_jwt_identity())
    return success("查询成功", list_rule_records(user_id, rule_id))

# 获取考勤统计
@attendance_bp.get("/stats")
@role_required("teacher")
def attendance_stats_api():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取周期
    period = (request.args.get("period") or "day").strip()
    # 获取日期
    date = (request.args.get("date") or "").strip()
    # 返回成功信息
    return success("查询成功", attendance_stats(user_id, period, date))


@attendance_bp.get("/stats/export")
@role_required("teacher")
def attendance_stats_export_api():
    user_id = int(get_jwt_identity())
    period = (request.args.get("period") or "day").strip()
    date = (request.args.get("date") or "").strip()
    stream, filename = export_attendance_stats_excel(user_id, period, date)
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
