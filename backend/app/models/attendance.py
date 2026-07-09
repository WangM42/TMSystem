"""考勤：签到规则、签到记录等模型定义。"""
from datetime import datetime

from app.extensions.database import db

# 签到规则
class AttendanceRule(db.Model):
    __tablename__ = "attendance_rule"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    start_date = db.Column(db.String(20), nullable=False)
    end_date = db.Column(db.String(20), nullable=False)
    daily_deadline = db.Column(db.String(10), nullable=False, default="23:59")
    location = db.Column(db.String(255), nullable=False)
    checkin_code = db.Column(db.String(50), nullable=False, default="")
    created_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self, include_code=True):
        data = {
            "id": self.id,
            "title": self.title,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "daily_deadline": self.daily_deadline,
            "location": self.location,
            "has_checkin_code": bool((self.checkin_code or "").strip()),
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
        if include_code:
            data["checkin_code"] = self.checkin_code or ""
        return data

# 签到记录
class AttendanceRecord(db.Model):
    __tablename__ = "attendance_record"

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(db.Integer, db.ForeignKey("attendance_rule.id"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False, index=True)
    checkin_day = db.Column(db.String(20), nullable=False, default="")
    checkin_time = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    checkin_location = db.Column(db.String(255), nullable=False, default="")

    __table_args__ = (db.UniqueConstraint("rule_id", "student_id", "checkin_day", name="uq_rule_student_day"),)

    def to_dict(self):
        return {
            "id": self.id,
            "rule_id": self.rule_id,
            "student_id": self.student_id,
            "checkin_day": self.checkin_day,
            "checkin_time": self.checkin_time.isoformat() if self.checkin_time else "",
            "checkin_location": self.checkin_location or "",
        }
