"""评分：团队评分、个人评分等模型定义。"""
from datetime import datetime

from app.extensions.database import db

# 团队评分
class GradeRecord(db.Model):
    __tablename__ = "grade_record"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, unique=True, index=True)
    team_score = db.Column(db.Float, nullable=False, default=0)
    team_weight = db.Column(db.Float, nullable=False, default=34)
    stage_task_weight = db.Column(db.Float, nullable=False, default=33)
    member_weight = db.Column(db.Float, nullable=False, default=33)
    personal_score = db.Column(db.Float, nullable=False, default=0)
    process_score = db.Column(db.Float, nullable=False, default=0)
    achievement_score = db.Column(db.Float, nullable=False, default=0)
    total_score = db.Column(db.Float, nullable=False, default=0)
    level = db.Column(db.String(20), nullable=False, default="不及格")
    graded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    graded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "team_score": self.team_score,
            "team_weight": self.team_weight,
            "stage_task_weight": self.stage_task_weight,
            "member_weight": self.member_weight,
            "personal_score": self.personal_score,
            "process_score": self.process_score,
            "achievement_score": self.achievement_score,
            "total_score": self.total_score,
            "level": self.level,
            "graded_by": self.graded_by,
            "graded_at": self.graded_at.isoformat() if self.graded_at else "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

# 个人评分
class GradeMemberScore(db.Model):
    __tablename__ = "grade_member_score"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    personal_score = db.Column(db.Float, nullable=False, default=0)
    total_score = db.Column(db.Float, nullable=False, default=0)
    level = db.Column(db.String(20), nullable=False, default="不及格")
    graded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    graded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    __table_args__ = (db.UniqueConstraint("team_id", "user_id", name="uq_grade_team_user"),)

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "user_id": self.user_id,
            "personal_score": self.personal_score,
            "total_score": self.total_score,
            "level": self.level,
            "graded_by": self.graded_by,
            "graded_at": self.graded_at.isoformat() if self.graded_at else "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
