"""系统用户表：登录账号、角色、班级关联；头像通过 avatar_path 存服务器本地路径。"""
from datetime import datetime

from app.extensions.database import db

# 系统用户
class User(db.Model):
    __tablename__ = "sys_user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    student_no = db.Column(db.String(64), nullable=True, index=True)
    name = db.Column(db.String(64), nullable=True, index=True)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=True)
    avatar_path = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    class_id = db.Column(db.Integer, db.ForeignKey("sys_class.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "student_no": self.student_no or self.username,
            "name": self.name or "",
            "role": self.role,
            "phone": self.phone,
            "avatar_path": self.avatar_path or "",
            "avatar_url": f"/api/auth/avatar/{self.id}" if self.avatar_path else "",
            "is_active": self.is_active,
            "class_id": self.class_id,
            "class_name": self.class_info.class_name if self.class_info else "",
        }
