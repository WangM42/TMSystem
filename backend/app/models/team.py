"""团队：团队信息、团队成员等模型定义。"""
from datetime import datetime

from app.extensions.database import db

# 团队
class Team(db.Model):
    __tablename__ = "team"

    id = db.Column(db.Integer, primary_key=True)
    team_name = db.Column(db.String(100), nullable=False, unique=True, index=True)
    slogan = db.Column(db.String(255), nullable=True)
    invite_code = db.Column(db.String(32), nullable=False, unique=True, index=True)
    review_status = db.Column(db.String(20), nullable=False, default="pending")
    reject_reason = db.Column(db.String(255), nullable=True)
    is_locked = db.Column(db.Boolean, nullable=False, default=False)
    created_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "team_name": self.team_name,
            "slogan": self.slogan or "",
            "invite_code": self.invite_code,
            "review_status": self.review_status,
            "reject_reason": self.reject_reason or "",
            "is_locked": self.is_locked,
            "created_by": self.created_by,
        }

# 团队成员
class TeamMember(db.Model):
    __tablename__ = "team_member"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, unique=True)
    is_leader = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    team = db.relationship("Team", backref=db.backref("members", lazy=True))
    user = db.relationship("User", backref=db.backref("team_binding", uselist=False))

    __table_args__ = (db.UniqueConstraint("team_id", "user_id", name="uq_team_user"),)

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "user_id": self.user_id,
            "is_leader": self.is_leader,
            "username": self.user.username if self.user else "",
            "name": self.user.name if self.user else "",
            "student_no": self.user.student_no if self.user else "",
            "role": self.user.role if self.user else "",
        }
