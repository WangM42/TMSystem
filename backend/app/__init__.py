"""Flask 应用工厂：加载配置、初始化扩展、注册路由与全局错误处理。"""
from flask import Flask

from app.common.exception import BusinessError
from app.common.response import fail
from app.config.config import get_config
from app.extensions.database import db, migrate
from app.extensions.jwt import jwt, register_jwt_callbacks
from app.routes import register_routes


def create_app():
    """构建并返回已配置好的 Flask 实例（便于测试与多实例场景）。"""
    app = Flask(__name__)
    app.config.from_object(get_config())

    # SQLAlchemy、迁移、JWT 及令牌校验回调
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    register_jwt_callbacks(jwt)

    register_routes(app)

    # 业务异常与 HTTP 异常统一为 JSON 结构返回
    @app.errorhandler(BusinessError)
    def handle_business_error(error):
        return fail(error.message, code=error.code)

    @app.errorhandler(404)
    def handle_not_found(_):
        return fail("接口不存在", code=404)

    @app.errorhandler(500)
    def handle_server_error(_):
        return fail("服务器内部错误", code=500)

    return app
