"""全局 ORM 与迁移扩展实例，在 create_app 中与具体 app 绑定。"""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# SQLAlchemy实例
db = SQLAlchemy()
# 迁移实例
migrate = Migrate()
