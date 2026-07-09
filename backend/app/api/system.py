"""系统探测与权限示例接口：健康检查、JWT 与 role_required 行为验证（联调/测试用）。"""
from flask import Blueprint
from flask_jwt_extended import get_jwt, jwt_required

from app.common.decorators import role_required
from app.common.response import success

system_bp = Blueprint("system", __name__, url_prefix="/api/system")

# 健康检查
@system_bp.get("/health")
def health():
    return success("服务正常")

# 登录拦截校验
@system_bp.get("/protected")
@jwt_required()
def protected():
    claims = get_jwt()
    return success("登录拦截校验通过", {"role": claims.get("role")})

# admin 权限校验
@system_bp.get("/admin-only")
@role_required("admin")
def admin_only():
    return success("admin 权限校验通过")

# teacher/admin 权限校验
@system_bp.get("/teacher-or-admin")
@role_required("teacher", "admin")
def teacher_or_admin():
    return success("teacher/admin 权限校验通过")
