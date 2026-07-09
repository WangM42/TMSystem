"""成果：团队成果、成果版本、成果审核等模型定义。"""
import json
from datetime import datetime

from app.extensions.database import db


def _parse_indicator_scores_map(raw_json):
    try:
        data = json.loads(raw_json or "{}")
    except json.JSONDecodeError:
        return {}
    out = {}
    for k, v in data.items():
        key = str(k)
        try:
            if v is None or v == "":
                out[key] = None
            else:
                out[key] = float(v)
        except (TypeError, ValueError):
            continue
    return out

# 团队成果
class Achievement(db.Model):
    __tablename__ = "achievement"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=True, unique=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="draft")
    current_version_no = db.Column(db.Integer, nullable=False, default=0)
    current_file_path = db.Column(db.Text, nullable=True)
    current_original_name = db.Column(db.String(255), nullable=True)
    current_mime_type = db.Column(db.String(100), nullable=True)
    current_file_size = db.Column(db.Integer, nullable=True)
    current_package_json = db.Column(db.Text, nullable=True)
    archive_category = db.Column(db.String(100), nullable=True)
    archived_at = db.Column(db.DateTime, nullable=True)
    archived_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    is_excellent = db.Column(db.Boolean, nullable=False, default=False)
    showcase_public = db.Column(db.Boolean, nullable=False, default=False)
    showcase_realname = db.Column(db.Boolean, nullable=False, default=False)
    showcase_at = db.Column(db.DateTime, nullable=True)
    showcase_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    showcase_team_name_snapshot = db.Column(db.String(200), nullable=True)
    review_score = db.Column(db.Float, nullable=True)
    review_indicator_scores_json = db.Column(db.Text, nullable=True)
    review_comment = db.Column(db.Text, nullable=True)
    review_completed = db.Column(db.Boolean, nullable=False, default=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "created_by": self.created_by,
            "status": self.status,
            "current_version_no": self.current_version_no,
            "current_original_name": self.current_original_name or "",
            "current_mime_type": self.current_mime_type or "",
            "current_file_size": self.current_file_size or 0,
            "current_package_files": json.loads(self.current_package_json or "[]"),
            "archive_category": self.archive_category or "",
            "archived_at": self.archived_at.isoformat() if self.archived_at else "",
            "archived_by": self.archived_by,
            "is_excellent": bool(self.is_excellent),
            "showcase_public": bool(self.showcase_public),
            "showcase_realname": bool(self.showcase_realname),
            "showcase_at": self.showcase_at.isoformat() if self.showcase_at else "",
            "showcase_by": self.showcase_by,
            "showcase_team_name_snapshot": self.showcase_team_name_snapshot or "",
            "review_score": self.review_score,
            "review_indicator_scores": _parse_indicator_scores_map(
                self.review_indicator_scores_json
            ),
            "review_comment": self.review_comment or "",
            "review_completed": bool(self.review_completed),
            "reviewer_id": self.reviewer_id,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else "",
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

# 成果版本
class AchievementVersion(db.Model):
    __tablename__ = "achievement_version"

    id = db.Column(db.Integer, primary_key=True)
    achievement_id = db.Column(
        db.Integer, db.ForeignKey("achievement.id"), nullable=False, index=True
    )
    version_no = db.Column(db.Integer, nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, nullable=False, default=0)
    mime_type = db.Column(db.String(100), nullable=True)
    package_json = db.Column(db.Text, nullable=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    submit_to_leader = db.Column(db.Boolean, nullable=False, default=False)
    leader_review_status = db.Column(db.String(20), nullable=False, default="none")
    leader_reviewer_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    leader_reviewed_at = db.Column(db.DateTime, nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("achievement_id", "version_no", name="uq_achievement_version_no"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "achievement_id": self.achievement_id,
            "version_no": self.version_no,
            "file_path": self.file_path,
            "original_name": self.original_name,
            "file_size": self.file_size,
            "mime_type": self.mime_type or "",
            "package_files": json.loads(self.package_json or "[]"),
            "uploaded_by": self.uploaded_by,
            "submit_to_leader": bool(self.submit_to_leader),
            "leader_review_status": self.leader_review_status or "none",
            "leader_reviewer_id": self.leader_reviewer_id,
            "leader_reviewed_at": self.leader_reviewed_at.isoformat()
            if self.leader_reviewed_at
            else "",
            "uploaded_at": self.uploaded_at.isoformat(),
        }


# 成果队员个人评分
class AchievementMemberScore(db.Model):
    __tablename__ = "achievement_member_score"

    id = db.Column(db.Integer, primary_key=True)
    achievement_id = db.Column(db.Integer, db.ForeignKey("achievement.id"), nullable=False, index=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    individual_score = db.Column(db.Float, nullable=False, default=0)
    weight_percent = db.Column(db.Float, nullable=False, default=100)
    final_score = db.Column(db.Float, nullable=False, default=0)
    graded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    graded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint("achievement_id", "user_id", name="uq_achievement_user"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "achievement_id": self.achievement_id,
            "team_id": self.team_id,
            "user_id": self.user_id,
            "individual_score": self.individual_score,
            "weight_percent": self.weight_percent,
            "final_score": self.final_score,
            "graded_by": self.graded_by,
            "graded_at": self.graded_at.isoformat() if self.graded_at else "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
