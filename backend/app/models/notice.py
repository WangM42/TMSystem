"""公告：公告信息、站内消息等模型定义。"""
from datetime import datetime

from app.extensions.database import db

# 公告
class Notice(db.Model):
    __tablename__ = "notice"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    sender_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    target_role = db.Column(db.String(20), nullable=False, default="student")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "sender_id": self.sender_id,
            "target_role": self.target_role,
            "created_at": self.created_at.isoformat(),
        }

# 站内消息
class SiteMessage(db.Model):
    __tablename__ = "site_message"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    notice_id = db.Column(db.Integer, db.ForeignKey("notice.id"), nullable=False, index=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    read_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (db.UniqueConstraint("user_id", "notice_id", name="uq_message_user_notice"),)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "notice_id": self.notice_id,
            "is_read": bool(self.is_read),
            "read_at": self.read_at.isoformat() if self.read_at else "",
            "created_at": self.created_at.isoformat(),
        }
