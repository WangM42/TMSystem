"""认证领域逻辑：注册开放学生/教师；登录签发 JWT，identity 为用户 id 字符串。"""
from flask_bcrypt import check_password_hash, generate_password_hash
from flask_jwt_extended import create_access_token

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.user import User

ALLOWED_REGISTER_ROLES = {"student", "teacher"}
ALL_ALLOWED_ROLES = {"admin", "teacher", "student"}

# 注册用户
def register_user(username: str, password: str, role: str, phone: str = None):
    """开放注册 student / teacher，写入默认展示名与学号字段（与用户名一致）。"""
    if not username or not password:
        raise BusinessError("用户名和密码不能为空", code=400)

    if role not in ALLOWED_REGISTER_ROLES:
        raise BusinessError("仅允许注册 student 或 teacher 角色", code=400)

    exists = User.query.filter_by(username=username).first()
    if exists:
        raise BusinessError("用户名已存在", code=409)
    # 生成哈希密码
    hashed_password = generate_password_hash(password).decode("utf-8")
    # 创建用户
    user = User(
        username=username,
        student_no=username,
        name=username,
        password=hashed_password,
        role=role,
        phone=phone,
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return user

# 登录用户
def login_user(username: str, password: str):
    """校验凭据与账号状态，返回 (User, access_token)。"""
    if not username or not password:
        raise BusinessError("用户名和密码不能为空", code=400)

    user = User.query.filter_by(username=username).first()
    if not user or not check_password_hash(user.password, password):
        raise BusinessError("用户名或密码错误", code=401)
    if not user.is_active:
        raise BusinessError("账号已被禁用，请联系管理员", code=403)

    if user.role not in ALL_ALLOWED_ROLES:
        raise BusinessError("用户角色不合法，请联系管理员", code=403)
    # 创建访问令牌
    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "username": user.username},
    )
    return user, token
