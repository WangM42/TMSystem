"""文档查重：文档库 CRUD 与查重接口。"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity

from app.common.decorators import role_required
from app.common.pagination import parse_pagination_args
from app.common.response import success
from app.services.doc_check_service import (
    delete_library_doc,
    list_library_docs,
    run_doc_check,
    upload_library_doc,
)

doc_check_bp = Blueprint("doc_check", __name__, url_prefix="/api/doc-check")


# 获取文档库列表
@doc_check_bp.get("/library")
@role_required("teacher", "admin")
def list_library_api():
    user_id = int(get_jwt_identity())
    page, page_size = parse_pagination_args(request.args)
    return success("查询成功", list_library_docs(user_id, page, page_size))


# 上传文档到文档库
@doc_check_bp.post("/library")
@role_required("teacher", "admin")
def upload_library_api():
    user_id = int(get_jwt_identity())
    file_storage = request.files.get("file")
    title = (request.form.get("title") or "").strip()
    item = upload_library_doc(user_id, file_storage, title=title)
    return success("文档已加入文档库", item.to_dict())


# 删除文档库中的文档
@doc_check_bp.delete("/library/<int:doc_id>")
@role_required("teacher", "admin")
def delete_library_api(doc_id):
    user_id = int(get_jwt_identity())
    delete_library_doc(user_id, doc_id)
    return success("已删除文档")


# 上传文档进行查重
@doc_check_bp.post("/check")
@role_required("teacher", "admin")
def run_check_api():
    user_id = int(get_jwt_identity())
    file_storage = request.files.get("file")
    data = run_doc_check(user_id, file_storage)
    return success("查重完成", data)
