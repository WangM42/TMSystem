"""根据环境变量 FLASK_ENV 选择配置类，未识别时回退到开发配置。"""
import os

from app.config.settings import DevelopmentConfig, config_map

 # 获取配置
def get_config():
    # 获取环境变量
    env = os.getenv("FLASK_ENV", "development").lower()
    # 返回配置
    return config_map.get(env, DevelopmentConfig)
