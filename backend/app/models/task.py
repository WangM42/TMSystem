"""任务：阶段任务、任务提交、团队成员任务等模型定义。"""
import json
from datetime import datetime

from app.extensions.database import db


def _task_submission_indicator_scores_dict(submission):
    """解析 task_submission.review_indicator_scores_json 为 {str(id): float}。"""
    if not submission or not getattr(submission, "review_indicator_scores_json", None):
        return {}
    try:
        data = json.loads(submission.review_indicator_scores_json)
        if not isinstance(data, dict):
            return {}
        out = {}
        for k, v in data.items():
            if v is None or v == "":
                continue
            try:
                out[str(k)] = float(v)
            except (TypeError, ValueError):
                continue
        return out
    except json.JSONDecodeError:
        return {}


stage_task_indicator = db.Table(
    "stage_task_indicator",
    db.Column("task_id", db.Integer, db.ForeignKey("stage_task.id"), primary_key=True),
    db.Column(
        "indicator_id", db.Integer, db.ForeignKey("indicator_point.id"), primary_key=True
    ),
)


# 阶段任务
class StageTask(db.Model):
    __tablename__ = "stage_task"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    deadline = db.Column(db.DateTime, nullable=False)
    score = db.Column(db.Float, nullable=False, default=100)
    allow_withdraw = db.Column(db.Boolean, nullable=False, default=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    outline_id = db.Column(db.Integer, db.ForeignKey("course_outline.id"), nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    outline = db.relationship("CourseOutline", backref=db.backref("stage_tasks", lazy=True))
    indicators = db.relationship(
        "IndicatorPoint", secondary=stage_task_indicator, lazy="subquery"
    )

    def to_dict(self):
        inds = sorted(self.indicators or [], key=lambda x: (x.sort_order, x.id))
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description or "",
            "deadline": self.deadline.isoformat() if self.deadline else "",
            "score": self.score,
            "allow_withdraw": bool(self.allow_withdraw),
            "teacher_id": self.teacher_id,
            "outline_id": self.outline_id,
            "outline_course_name": (self.outline.course_name if self.outline else "")
            or (self.outline.title if self.outline else "")
            or "",
            "indicator_ids": [i.id for i in inds],
            "indicator_names": [i.name for i in inds],
            "review_indicators": [
                {
                    "id": i.id,
                    "name": i.name or i.indicator_no or str(i.id),
                    "weight": float(i.weight or 0),
                }
                for i in inds
            ],
        }

# 任务提交
class TaskSubmission(db.Model):
    __tablename__ = "task_submission"

    id = db.Column(db.Integer, primary_key=True)
    task_id = db.Column(db.Integer, db.ForeignKey("stage_task.id"), nullable=False, index=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    submitted_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    content = db.Column(db.Text, nullable=True)
    files_json = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="completed")
    feedback = db.Column(db.Text, nullable=True)
    review_score = db.Column(db.Float, nullable=True)
    review_indicator_scores_json = db.Column(db.Text, nullable=True)
    feedback_completed = db.Column(db.Boolean, nullable=False, default=False)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (db.UniqueConstraint("task_id", "team_id", name="uq_task_team"),)

    def to_dict(self):
        return {
            "id": self.id,
            "task_id": self.task_id,
            "team_id": self.team_id,
            "submitted_by": self.submitted_by,
            "content": self.content or "",
            "files_json": self.files_json or "[]",
            "status": self.status,
            "feedback": self.feedback or "",
            "review_score": self.review_score,
            "review_indicator_scores": _task_submission_indicator_scores_dict(self),
            "feedback_completed": bool(self.feedback_completed),
            "reviewer_id": self.reviewer_id,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else "",
            "submitted_at": self.submitted_at.isoformat(),
        }


# 阶段任务个人评分
class TaskMemberScore(db.Model):
    __tablename__ = "task_member_score"

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey("task_submission.id"), nullable=False, index=True)
    task_id = db.Column(db.Integer, db.ForeignKey("stage_task.id"), nullable=False, index=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    individual_score = db.Column(db.Float, nullable=False, default=0)
    final_score = db.Column(db.Float, nullable=False, default=0)
    graded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    graded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint("submission_id", "user_id", name="uq_task_submission_user"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "submission_id": self.submission_id,
            "task_id": self.task_id,
            "team_id": self.team_id,
            "user_id": self.user_id,
            "individual_score": self.individual_score,
            "final_score": self.final_score,
            "graded_by": self.graded_by,
            "graded_at": self.graded_at.isoformat() if self.graded_at else "",
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


# 团队成员任务
class TeamMemberTask(db.Model):
    __tablename__ = "team_member_task"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    assignee_user_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    deadline = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending")
    submit_content = db.Column(db.Text, nullable=True)
    files_json = db.Column(db.Text, nullable=True)
    feedback = db.Column(db.Text, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "title": self.title,
            "description": self.description or "",
            "assignee_user_id": self.assignee_user_id,
            "created_by": self.created_by,
            "deadline": self.deadline.isoformat() if self.deadline else "",
            "status": self.status,
            "submit_content": self.submit_content or "",
            "files_json": self.files_json or "[]",
            "feedback": self.feedback or "",
            "reviewed_by": self.reviewed_by,
            "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else "",
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else "",
            "completed_at": self.completed_at.isoformat() if self.completed_at else "",
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
