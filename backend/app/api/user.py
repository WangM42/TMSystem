"""用户：管理、导入、重置密码、启用禁用等 REST 入口，业务在 user_service。"""
from flask import Blueprint, request, send_file

from app.common.decorators import role_required
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.user_service import (
    commit_students_import,
    create_user,
    delete_user,
    get_import_errors,
    preview_students_import,
    query_users,
    reset_password,
    set_user_active,
    update_user,
)
from app.utils.excel_util import export_error_rows_to_bytes, export_template_bytes
from app.utils.upload_util import save_upload_file

user_bp = Blueprint("user", __name__, url_prefix="/api/users")

# 获取用户列表
@user_bp.get("")
@role_required("admin")
def list_users():
    # 获取分页参数
    page, page_size = parse_pagination_args(request.args)
    # 查询用户
    data = query_users(
        student_no=(request.args.get("student_no") or "").strip(),
        name=(request.args.get("name") or "").strip(),
        role=(request.args.get("role") or "").strip(),
        page=page,
        page_size=page_size,
    )
    return success("查询成功", data)

# 新增用户
@user_bp.post("")
@role_required("admin")
def add_user():
    user = create_user(request.get_json(silent=True) or {})
    return success("新增用户成功", user.to_dict())

# 修改用户
@user_bp.put("/<int:user_id>")
@role_required("admin")
def edit_user(user_id):
    user = update_user(user_id, request.get_json(silent=True) or {})
    return success("编辑用户成功", user.to_dict())

# 删除用户
@user_bp.delete("/<int:user_id>")
@role_required("admin")
def remove_user(user_id):
    delete_user(user_id)
    return success("删除用户成功")

# 重置密码
@user_bp.post("/<int:user_id>/reset-password")
@role_required("admin")
def user_reset_password(user_id):
    body = request.get_json(silent=True) or {}
    user = reset_password(user_id, body.get("password") or "123456")
    return success("重置密码成功", user.to_dict())

# 启用禁用用户
@user_bp.post("/<int:user_id>/set-active")
@role_required("admin")
def user_set_active(user_id):
    body = request.get_json(silent=True) or {}
    user = set_user_active(user_id, body.get("is_active", True))
    msg = "账号已启用" if user.is_active else "账号已禁用"
    return success(msg, user.to_dict())

# 预览导入用户
@user_bp.post("/import/preview")
@role_required("admin")
def users_import_preview():
    # 获取文件
    file_storage = request.files.get("file")
    # 保存文件
    file_path = save_upload_file(file_storage, "imports")
    # 预览用户
    data = preview_students_import(file_path)
    return success("预览成功", data)

# 提交导入用户
@user_bp.post("/import/commit")
@role_required("admin")
def users_import_commit():
    # 获取请求数据
    body = request.get_json(silent=True) or {}
    # 提交导入用户
    data = commit_students_import(
        token=body.get("token", ""),
        default_password=body.get("default_password") or "123456",
        operator=body.get("operator") or "admin",
    )
    return success("导入成功", data)

# 导出导入用户错误
@user_bp.get("/import/errors/<token>")
@role_required("admin")
def users_import_errors_export(token):
    # 获取导入错误
    error_rows = get_import_errors(token)
    # 导出导入错误
    file_buffer = export_error_rows_to_bytes(error_rows)
    return send_file(
        file_buffer,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=f"import_errors_{token[:8]}.xlsx",
    )

# 导出导入用户模板
@user_bp.get("/import/template")
@role_required("admin")
def users_import_template():
    # 导出导入用户模板
    file_buffer = export_template_bytes()
    # 返回文件
    return send_file(
        file_buffer,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="student_import_template.xlsx",
    )
