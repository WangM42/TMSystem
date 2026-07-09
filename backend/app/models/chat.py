"""聊天：聊天消息等模型定义。"""
from datetime import datetime

from app.extensions.database import db

# 聊天消息
class ChatMessage(db.Model):
    __tablename__ = "chat_message"

    id = db.Column(db.Integer, primary_key=True)
    scope = db.Column(db.String(20), nullable=False, default="all", index=True)  # all | team
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=True, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    def to_dict(self):
        return {
            "id": self.id,
            "scope": self.scope,
            "team_id": self.team_id,
            "sender_id": self.sender_id,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
        }
