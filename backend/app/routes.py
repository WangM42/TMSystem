"""集中注册各业务模块 Blueprint，与 app.api 下分包一一对应。"""
from app.api.achievement import achievement_bp
from app.api.notice import notice_bp
from app.api.grade import grade_bp
from app.api.auth import auth_bp
from app.api.system import system_bp
from app.api.task import task_bp
from app.api.team import class_bp, team_bp
from app.api.topic import topic_bp
from app.api.user import user_bp
from app.api.attendance import attendance_bp
from app.api.chat import chat_bp
from app.api.doc_check import doc_check_bp


def register_routes(app):
    """将 REST 接口蓝图挂到应用上（前缀与命名在各 bp 内定义）。"""
    app.register_blueprint(auth_bp)
    app.register_blueprint(system_bp)
    app.register_blueprint(achievement_bp)
    app.register_blueprint(notice_bp)
    app.register_blueprint(grade_bp)
    app.register_blueprint(task_bp)
    app.register_blueprint(class_bp)
    app.register_blueprint(team_bp)
    app.register_blueprint(topic_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(doc_check_bp)
