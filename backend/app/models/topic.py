"""课题：课程大纲、指标点、课题、选题等模型定义。"""
from datetime import datetime

from app.extensions.database import db

topic_indicator = db.Table(
    "topic_indicator",
    db.Column("topic_id", db.Integer, db.ForeignKey("topic.id"), primary_key=True),
    db.Column(
        "indicator_id", db.Integer, db.ForeignKey("indicator_point.id"), primary_key=True
    ),
)

# 课程大纲
class CourseOutline(db.Model):
    __tablename__ = "course_outline"

    id = db.Column(db.Integer, primary_key=True)
    course_name = db.Column(db.String(200), nullable=False, default="")
    course_code = db.Column(db.String(100), nullable=True)
    credits = db.Column(db.Float, nullable=True)
    total_hours = db.Column(db.Integer, nullable=True)
    course_intro = db.Column(db.Text, nullable=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False, default="")
    source_type = db.Column(db.String(20), nullable=False, default="online")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "course_name": self.course_name or "",
            "course_code": self.course_code or "",
            "credits": self.credits,
            "total_hours": self.total_hours,
            "course_intro": self.course_intro or "",
            "title": self.title,
            "content": self.content,
            "source_type": self.source_type,
        }

# 指标点
class IndicatorPoint(db.Model):
    __tablename__ = "indicator_point"

    id = db.Column(db.Integer, primary_key=True)
    outline_id = db.Column(db.Integer, db.ForeignKey("course_outline.id"), nullable=True)
    indicator_no = db.Column(db.String(50), nullable=True)
    description = db.Column(db.Text, nullable=False, default="")
    course_objective = db.Column(db.String(255), nullable=True)
    capability_dimension = db.Column(db.String(255), nullable=True)
    name = db.Column(db.String(200), nullable=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    weight = db.Column(db.Float, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    outline = db.relationship("CourseOutline", backref=db.backref("indicators", lazy=True))

    def to_dict(self):
        return {
            "id": self.id,
            "outline_id": self.outline_id,
            "indicator_no": self.indicator_no or "",
            "description": self.description or self.name or "",
            "course_objective": self.course_objective or "",
            "capability_dimension": self.capability_dimension or "",
            "name": self.name,
            "sort_order": self.sort_order,
            "weight": self.weight,
        }

# 课题
class Topic(db.Model):
    __tablename__ = "topic"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(100), nullable=True)
    difficulty = db.Column(db.String(20), nullable=True)
    outline_id = db.Column(db.Integer, db.ForeignKey("course_outline.id"), nullable=True)
    max_teams = db.Column(db.Integer, nullable=False, default=1)
    deadline = db.Column(db.DateTime, nullable=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    outline = db.relationship("CourseOutline", backref=db.backref("topics", lazy=True))

    def to_dict(self):
        indicator_names = []
        if self.outline_id:
            indicator_names = [
                i.name
                for i in sorted(
                    IndicatorPoint.query.filter_by(outline_id=self.outline_id).all(),
                    key=lambda x: (x.sort_order, x.id),
                )
            ]
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description or "",
            "category": self.category or "",
            "difficulty": self.difficulty or "",
            "outline_id": self.outline_id,
            "outline_course_name": self.outline.course_name if self.outline else "",
            "max_teams": self.max_teams,
            "deadline": self.deadline.isoformat() if self.deadline else "",
            "teacher_id": self.teacher_id,
            "indicator_names": indicator_names,
        }

# 选题
class TopicSelection(db.Model):
    __tablename__ = "topic_selection"

    id = db.Column(db.Integer, primary_key=True)
    team_id = db.Column(db.Integer, db.ForeignKey("team.id"), nullable=False, unique=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("topic.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    reject_reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    topic = db.relationship("Topic", backref=db.backref("selections", lazy=True))

    def to_dict(self):
        return {
            "id": self.id,
            "team_id": self.team_id,
            "topic_id": self.topic_id,
            "status": self.status,
            "reject_reason": self.reject_reason or "",
            "created_at": self.created_at.isoformat(),
        }
