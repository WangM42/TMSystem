"""文档查重：教师上传到查重文档库的参考文档及其 shingle 指纹。"""
from datetime import datetime

from sqlalchemy.dialects.mysql import LONGTEXT

from app.extensions.database import db


# 文档查重库文档
class DocCheckDoc(db.Model):
    __tablename__ = "doc_check_doc"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.Text, nullable=False)
    file_size = db.Column(db.Integer, nullable=False, default=0)
    mime_type = db.Column(db.String(100), nullable=True)
    # 归一化后文本的 sha256，用于精确去重
    content_hash = db.Column(db.String(64), nullable=False, index=True)
    word_count = db.Column(db.Integer, nullable=False, default=0)
    shingle_count = db.Column(db.Integer, nullable=False, default=0)
    # 字符级 5-gram 哈希集合（uint64 列表）的 JSON；大文档可超 64KB，须 LONGTEXT
    shingles_json = db.Column(LONGTEXT, nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("sys_user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "original_name": self.original_name,
            "file_size": self.file_size,
            "mime_type": self.mime_type or "",
            "word_count": self.word_count,
            "shingle_count": self.shingle_count,
            "uploaded_by": self.uploaded_by,
            "created_at": self.created_at.isoformat() if self.created_at else "",
        }
