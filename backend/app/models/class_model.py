"""班级：班级信息、班级成员等模型定义。"""
from app.extensions.database import db

# 班级
class ClassModel(db.Model):
    __tablename__ = "sys_class"

    id = db.Column(db.Integer, primary_key=True)
    class_name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    major = db.Column(db.String(100), nullable=True)
    grade = db.Column(db.String(50), nullable=True)

    users = db.relationship("User", backref="class_info", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "class_name": self.class_name,
            "major": self.major or "",
            "grade": self.grade or "",
            "member_count": len(self.users) if self.users is not None else 0,
        }
