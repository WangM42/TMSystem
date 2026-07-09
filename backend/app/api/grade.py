"""评分：团队评分、个人评分、重算等 REST 入口，业务在 grade_service。"""
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity

from app.common.decorators import role_required
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.grade_analysis_service import (
    build_analysis_dashboard,
    build_grade_analysis_report_excel,
)
from app.services.grade_service import (
    export_grades_dimension_excel,
    list_team_grades,
    my_grade,
    recalculate_all_grades,
    upsert_member_grade,
    upsert_team_grade,
)

grade_bp = Blueprint("grade", __name__, url_prefix="/api/grades")

# 获取团队评分
@grade_bp.get("")
@role_required("teacher", "admin")
def list_grade_api():
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_team_grades(user_id, page=page, page_size=page_size))


# 成绩分析看板数据（教师本班 / 管理员全校）
@grade_bp.get("/analysis/dashboard")
@role_required("teacher", "admin")
def grade_analysis_dashboard_api():
    user_id = int(get_jwt_identity())
    outline_id = request.args.get("outline_id")
    data = build_analysis_dashboard(user_id, outline_id_for_trend=outline_id)
    return success("查询成功", data)


# 成绩分析：课程目标达成计算表（Excel）
@grade_bp.get("/analysis/report.xlsx")
@role_required("teacher", "admin")
def grade_analysis_report_xlsx_api():
    user_id = int(get_jwt_identity())
    outline_id = request.args.get("outline_id")
    achieve_expect = request.args.get("achieve_expect")
    stream, filename = build_grade_analysis_report_excel(
        user_id,
        outline_id_for_trend=outline_id,
        achieve_expect=achieve_expect,
    )
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# 按维度导出实训成绩（教师本班 / 管理员全校）
@grade_bp.get("/export-dimension")
@role_required("teacher", "admin")
def export_grades_dimension_api():
    user_id = int(get_jwt_identity())
    kind = (request.args.get("kind") or "").strip().lower()
    stream, filename = export_grades_dimension_excel(user_id, kind)
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# 保存团队评分
@grade_bp.post("/team/<int:team_id>/scores")
@role_required("teacher")
def upsert_grade_api(team_id):
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    item = upsert_team_grade(
        user_id,
        team_id,
        team_weight=payload.get("team_weight"),
        member_weight=payload.get("member_weight"),
        stage_task_weight=payload.get("stage_task_weight"),
        achievement_weight=payload.get("achievement_weight"),
        personal_weight=payload.get("personal_weight"),
    )
    return success("团队权重保存成功", item.to_dict())

# 保存个人评分
@grade_bp.post("/team/<int:team_id>/member/<int:user_id>/score")
@role_required("teacher")
def upsert_member_grade_api(team_id, user_id):
    # 获取用户ID
    operator_id = int(get_jwt_identity())
    # 获取请求数据
    payload = request.get_json(silent=True) or {}
    # 获取个人评分
    personal_score = payload.get("personal_score")
    # 如果个人评分不存在，则使用成果评分
    if personal_score is None:
        personal_score = payload.get("achievement_score", 0)
    item = upsert_member_grade(operator_id, team_id, user_id, personal_score)
    return success("个人评分保存成功", item.to_dict())

# 自动重算
@grade_bp.post("/recalculate")
@role_required("teacher")
def recalculate_api():
    user_id = int(get_jwt_identity())
    return success("自动重算成功", recalculate_all_grades(user_id))

# 获取个人评分
@grade_bp.get("/my")
@role_required("student")
def my_grade_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", my_grade(user_id))
