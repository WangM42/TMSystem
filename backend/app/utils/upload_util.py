"""上传工具：文件验证、保存、目录创建等。"""
import os
from datetime import datetime
from uuid import uuid4

from flask import current_app
from werkzeug.utils import secure_filename

from app.common.exception import BusinessError

# 确保上传目录
def ensure_upload_dir(sub_dir="imports"):
    # 生成完整路径
    base_dir = os.path.join(current_app.root_path, "uploads", sub_dir)
    # 创建目录
    os.makedirs(base_dir, exist_ok=True)
    # 返回完整路径
    return base_dir

# 验证上传文件
def validate_upload_file(file_storage, allowed_exts=(".xlsx",)):
    # 如果文件不存在，则抛出错误
    if not file_storage or not file_storage.filename:
        # 抛出错误
        raise BusinessError("请上传文件", 400)
    # 获取文件名
    filename = secure_filename(file_storage.filename)
    # 如果允许的扩展名不为空，则检查文件扩展名
    if allowed_exts:
        if not any(filename.lower().endswith(ext.lower()) for ext in allowed_exts):
            raise BusinessError(f"仅支持 {', '.join(allowed_exts)} 文件", 400)
    return filename

# 保存上传文件
def save_upload_file(file_storage, sub_dir="imports", allowed_exts=(".xlsx",)):
    # 验证上传文件
    filename = validate_upload_file(file_storage, allowed_exts=allowed_exts)
    # 确保上传目录
    upload_dir = ensure_upload_dir(sub_dir)
    # 生成唯一ID
    unique_id = uuid4().hex[:8]
    # 生成新文件名
    new_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{unique_id}_{filename}"
    # 生成文件路径
    file_path = os.path.join(upload_dir, new_name)
    # 保存文件
    file_storage.save(file_path)
    # 返回文件路径
    return file_path
