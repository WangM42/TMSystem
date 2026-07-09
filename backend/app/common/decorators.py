"""接口层装饰器：在 JWT 校验通过后按声明角色限制访问。"""
from functools import wraps

from flask_jwt_extended import get_jwt, verify_jwt_in_request

from app.common.response import fail


def role_required(*roles):
    """要求当前 Token 的 additional_claims 中含 role，且属于 roles 之一。"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 验证JWT
            verify_jwt_in_request()
            # 获取JWT
            claims = get_jwt()
            # 获取用户角色
            user_role = claims.get("role")
            # 如果用户角色不在角色列表中，则返回错误
            if user_role not in roles:
                return fail("无权限访问该资源", code=403)
            # 返回结果
            return func(*args, **kwargs)

        return wrapper

    return decorator
