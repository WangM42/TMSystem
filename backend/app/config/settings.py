"""Flask 配置类：敏感项优先读环境变量，默认值仅用于本地开发。"""
import os
from datetime import timedelta

# 基础配置
class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "tmsystem-dev-secret")
    # 数据库URI
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URI", "mysql+pymysql://root:123456@127.0.0.1:3306/tmsystem?charset=utf8mb4"
    )
    # 是否跟踪修改
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # JWT密钥
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "tmsystem-jwt-secret")
    # JWT访问令牌过期时间
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "120"))
    )

# 开发配置
class DevelopmentConfig(BaseConfig):
    DEBUG = True

# 测试配置
class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "TEST_DATABASE_URI",
        os.getenv(
            "DATABASE_URI",
            "mysql+pymysql://root:123456@127.0.0.1:3306/tmsystem_test?charset=utf8mb4",
        ),
    )

# 生产配置
class ProductionConfig(BaseConfig):
    DEBUG = False

# 配置映射
config_map = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
