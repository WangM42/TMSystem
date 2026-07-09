"""团队：创建、修改、解散、成员管理、审核、统计等 REST 入口，业务在 team_service。"""
from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.common.exception import BusinessError
from app.common.decorators import role_required
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.class_service import (
    create_class,
    delete_class,
    get_class_members,
    list_classes,
    update_class,
)
from app.services.team_service import (
    adjust_member,
    assign_unassigned_student,
    can_review_team,
    change_leader,
    create_team,
    export_all_teams_excel,
    force_dissolve_team,
    get_my_team,
    get_team_members,
    get_team_statistics,
    join_team_by_invite,
    list_teams_for_admin,
    list_teams_for_review,
    list_team_groups_for_review,
    list_unassigned_students_for_review,
    remove_member,
    review_team,
    submit_team_review,
    update_team,
)

class_bp = Blueprint("class", __name__, url_prefix="/api/classes")
team_bp = Blueprint("team", __name__, url_prefix="/api/teams")

# 获取班级列表
@class_bp.get("")
@role_required("admin")
def get_classes():
    return success("查询成功", list_classes())

# 创建班级
@class_bp.post("")
@role_required("admin")
def add_class():
    item = create_class(request.get_json(silent=True) or {})
    return success("创建班级成功", item.to_dict())

# 修改班级
@class_bp.put("/<int:class_id>")
@role_required("admin")
def edit_class(class_id):
    item = update_class(class_id, request.get_json(silent=True) or {})
    return success("修改班级成功", item.to_dict())

# 删除班级
@class_bp.delete("/<int:class_id>")
@role_required("admin")
def remove_class(class_id):
    delete_class(class_id)
    return success("删除班级成功")

# 获取班级成员
@class_bp.get("/<int:class_id>/members")
@role_required("admin")
def class_members(class_id):
    data = get_class_members(class_id)
    return success("班级成员查询成功", {"items": data, "list": data, "rows": data, "data": data, "total": len(data), "page": 1, "page_size": len(data), "pages": 1})

# 创建团队
@team_bp.post("")
@jwt_required()
def create_team_api():
    user_id = int(get_jwt_identity())
    team = create_team(user_id, request.get_json(silent=True) or {})
    return success("团队创建成功", team.to_dict())

# 获取我的团队
@team_bp.get("/my")
@jwt_required()
def my_team_api():
    user_id = int(get_jwt_identity())
    team = get_my_team(user_id)
    if not team:
        return success("当前无团队", None)
    data = team.to_dict()
    data["members"] = get_team_members(team.id)
    return success("查询成功", data)

# 加入团队
@team_bp.post("/join")
@jwt_required()
def join_team_api():
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    team = join_team_by_invite(user_id, body.get("invite_code"))
    return success("加入团队成功", team.to_dict())

# 修改团队
@team_bp.put("/<int:team_id>")
@jwt_required()
def update_team_api(team_id):
    user_id = int(get_jwt_identity())
    team = update_team(user_id, team_id, request.get_json(silent=True) or {})
    return success("修改成功", team.to_dict())

# 移除团队成员
@team_bp.post("/<int:team_id>/remove-member")
@jwt_required()
def remove_member_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    remove_member(user_id, team_id, int(body.get("member_user_id")))
    return success("移除成员成功")

# 更换队长
@team_bp.post("/<int:team_id>/change-leader")
@jwt_required()
def change_leader_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    change_leader(user_id, team_id, int(body.get("new_leader_user_id")))
    return success("更换队长成功")

# 提交团队审核
@team_bp.post("/<int:team_id>/submit-review")
@jwt_required()
def submit_review_api(team_id):
    user_id = int(get_jwt_identity())
    team = submit_team_review(user_id, team_id)
    return success("提交审核成功", team.to_dict())

# 获取团队审核列表
@team_bp.get("/review")
@role_required("teacher")
def review_list_api():
    user_id = int(get_jwt_identity())
    status = (request.args.get("status") or "").strip()
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_teams_for_review(user_id, status, page=page, page_size=page_size))

# 获取团队审核分组列表
@team_bp.get("/review/groups")
@role_required("teacher")
def review_group_list_api():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取状态
    status = (request.args.get("status") or "").strip()
    # 获取分组方式
    group_by = (request.args.get("group_by") or "class").strip()
    page, page_size = parse_pagination_args(request.args)
    # 分组方式不是班级或主题分类，则默认分组方式为班级
    if group_by not in {"class", "topic_category"}:
        group_by = "class"
    # 返回成功信息
    return success("查询成功", list_team_groups_for_review(user_id, group_by=group_by, status=status, page=page, page_size=page_size))


# 获取本班未加入团队学生
@team_bp.get("/review/unassigned-students")
@role_required("teacher")
def review_unassigned_students_api():
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_unassigned_students_for_review(user_id, page=page, page_size=page_size))

# 审核团队
@team_bp.post("/<int:team_id>/review")
@role_required("teacher")
def review_team_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    team = review_team(user_id, team_id, body.get("action"), body.get("reason", ""))
    return success("审核完成", team.to_dict())

# 获取团队成员
@team_bp.get("/<int:team_id>/members")
@role_required("teacher")
def team_members_for_teacher_api(team_id):
    user_id = int(get_jwt_identity())
    if not can_review_team(user_id, team_id):
        raise BusinessError("仅可查看本班级团队", 403)
    members = get_team_members(team_id)
    return success(
        "查询成功",
        {
            "items": members,
            "data": members,
            "list": members,
            "rows": members,
            "total": len(members),
            "page": 1,
            "page_size": len(members),
            "pages": 1,
        },
    )

# 调整团队成员
@team_bp.post("/<int:team_id>/adjust-member")
@role_required("teacher")
def adjust_member_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    adjust_member(user_id, team_id, int(body.get("user_id")), int(body.get("target_team_id")))
    return success("成员调整成功")


# 指定未加入团队学生到目标团队
@team_bp.post("/<int:team_id>/assign-unassigned-student")
@role_required("teacher")
def assign_unassigned_student_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    member = assign_unassigned_student(user_id, team_id, int(body.get("user_id") or 0))
    return success("指定团队成功", member.to_dict())

# 获取团队统计
@team_bp.get("/admin/statistics")
@role_required("admin")
def team_statistics_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", get_team_statistics(user_id))


# 管理员：全量团队列表（只读，用于强制解散等，不含审核操作）
@team_bp.get("/admin/list")
@role_required("admin")
def admin_team_list_api():
    user_id = int(get_jwt_identity())
    status = (request.args.get("status") or "").strip()
    return success("查询成功", list_teams_for_admin(user_id, status))

# 导出团队
@team_bp.get("/admin/export")
@role_required("admin")
def export_teams_api():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 导出团队
    stream, filename = export_all_teams_excel(user_id)
    # 返回文件
    return send_file(
        stream,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

# 强制解散团队
@team_bp.post("/admin/<int:team_id>/force-dissolve")
@role_required("admin")
def force_dissolve_team_api(team_id):
    user_id = int(get_jwt_identity())
    body = request.get_json(silent=True) or {}
    data = force_dissolve_team(user_id, team_id, body.get("reason", ""))
    return success("团队已强制解散", data)
