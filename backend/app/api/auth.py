"""认证与用户资料接口：注册、登录、JWT 登出黑名单、个人信息与头像。"""
import os

from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required
from flask_bcrypt import check_password_hash, generate_password_hash

from app.common.response import fail, success
from app.common.exception import BusinessError
from app.extensions.jwt import token_blocklist
from app.extensions.database import db
from app.models.user import User
from app.services.auth_service import login_user, register_user
from app.utils.upload_util import save_upload_file

# 前端登录态使用 Bearer Token，由 flask-jwt-extended 校验
auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

# 学生注册
@auth_bp.post("/register/student")
def register_student():
    data = request.get_json(silent=True) or {}
    user = register_user(
        username=data.get("username", "").strip(),
        password=data.get("password", ""),
        role="student",
        phone=data.get("phone"),
    )
    return success("学生注册成功", user.to_dict())

# 教师注册
@auth_bp.post("/register/teacher")
def register_teacher():
    data = request.get_json(silent=True) or {}
    user = register_user(
        username=data.get("username", "").strip(),
        password=data.get("password", ""),
        role="teacher",
        phone=data.get("phone"),
    )
    return success("教师注册成功", user.to_dict())

# 登录
@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    user, token = login_user(
        username=data.get("username", "").strip(),
        password=data.get("password", ""),
    )
    return success(
        "登录成功",
        {
            "token": token,
            "token_type": "Bearer",
            "user": user.to_dict(),
        },
    )

# 退出登录
@auth_bp.post("/logout")
@jwt_required()
def logout():
    # 获取JWT的jti
    jti = get_jwt().get("jti")
    # 如果jti存在，则添加到黑名单
    if jti:
        token_blocklist.add(jti)
    return success("退出登录成功，请前端清除 Token 并跳转登录页")

# 获取个人信息
@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return fail("用户不存在", code=404)
    return success("获取用户信息成功", user.to_dict())

# 更新个人信息
@auth_bp.put("/me")
@jwt_required()
def update_me():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return fail("用户不存在", code=404)
    payload = request.get_json(silent=True) or {}
    if payload.get("name") is not None:
        user.name = (payload.get("name") or "").strip()
    if payload.get("phone") is not None:
        user.phone = (payload.get("phone") or "").strip()
    db.session.commit()
    return success("个人信息更新成功", user.to_dict())

# 修改密码
@auth_bp.post("/change-password")
@jwt_required()
def change_password():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return fail("用户不存在", code=404)
    payload = request.get_json(silent=True) or {}
    old_password = payload.get("old_password") or ""
    new_password = payload.get("new_password") or ""
    if not old_password or not new_password:
        raise BusinessError("旧密码和新密码不能为空", 400)
    if len(new_password) < 6:
        raise BusinessError("新密码长度不能少于6位", 400)
    if not check_password_hash(user.password, old_password):
        raise BusinessError("旧密码不正确", 400)
    user.password = generate_password_hash(new_password).decode("utf-8")
    db.session.commit()
    return success("密码修改成功")

# 上传头像
@auth_bp.post("/avatar")
@jwt_required()
def upload_avatar():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    if not user:
        return fail("用户不存在", code=404)
    # 获取文件
    file_storage = request.files.get("file")
    # 保存头像
    file_path = save_upload_file(file_storage, sub_dir="avatars", allowed_exts=(".png", ".jpg", ".jpeg", ".webp"))
    # 如果用户有头像，则删除旧头像
    if user.avatar_path and os.path.exists(user.avatar_path):
        # 如果删除旧头像失败，则不进行后续操作
        try:
            os.remove(user.avatar_path)
        except OSError:
            pass
    # 更新用户头像路径
    user.avatar_path = file_path
    # 提交数据库操作
    db.session.commit()
    # 返回成功信息
    return success("头像上传成功", user.to_dict())

# 获取头像
@auth_bp.get("/avatar/<int:user_id>")
@jwt_required()
def get_avatar(user_id):
    # 获取用户
    user = User.query.get(user_id)
    # 如果用户不存在或者头像路径不存在，则返回头像不存在
    if not user or not user.avatar_path or not os.path.exists(user.avatar_path):
        return fail("头像不存在", code=404)
    # 获取头像文件名
    filename = os.path.basename(user.avatar_path)
    # 返回头像文件
    return send_file(user.avatar_path, as_attachment=False, download_name=filename)
