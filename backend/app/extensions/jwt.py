"""JWT 扩展与登出黑名单：logout 时将 jti 写入内存集合，进程重启后失效。"""
from flask_jwt_extended import JWTManager

from app.common.response import fail

# JWT实例
jwt = JWTManager()
# 令牌黑名单
token_blocklist = set()

# 注册JWT回调
def register_jwt_callbacks(jwt_manager: JWTManager):
    """注册各类 Token 异常时的 JSON 响应，避免默认 HTML 错误页。"""
    @jwt_manager.expired_token_loader
    def on_expired_token(jwt_header, jwt_payload):
        return fail("Token 已过期，请重新登录", code=401)

    @jwt_manager.invalid_token_loader
    def on_invalid_token(_error):
        return fail("Token 无效", code=401)

    @jwt_manager.unauthorized_loader
    def on_missing_token(_error):
        return fail("未登录或缺少 Token", code=401)

    @jwt_manager.revoked_token_loader
    def on_revoked_token(jwt_header, jwt_payload):
        return fail("Token 已失效，请重新登录", code=401)

    # 检查令牌是否在黑名单中
    @jwt_manager.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        return jwt_payload.get("jti") in token_blocklist
