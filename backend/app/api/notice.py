"""公告：发布、查看、标记已读、删除等 REST 入口，业务在 notice_service。"""
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.common.decorators import role_required
from app.common.response import success
from app.services.notice_service import (
    delete_read_message,
    list_my_messages,
    list_notices,
    mark_message_read,
    publish_notice,
    unread_message_count,
)

notice_bp = Blueprint("notice", __name__, url_prefix="/api/notices")

# 发布公告
@notice_bp.post("")
@role_required("teacher", "admin")
def publish_notice_api():
    user_id = int(get_jwt_identity())
    item = publish_notice(user_id, request.get_json(silent=True) or {})
    return success("公告发布成功", item.to_dict())

# 获取公告列表
@notice_bp.get("")
@jwt_required()
def list_notice_api():
    return success("查询成功", list_notices())

# 获取我的消息
@notice_bp.get("/messages")
@jwt_required()
def my_messages_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", list_my_messages(user_id))

# 获取未读消息数量
@notice_bp.get("/messages/unread-count")
@jwt_required()
def unread_count_api():
    user_id = int(get_jwt_identity())
    return success("查询成功", {"count": unread_message_count(user_id)})

# 标记消息已读
@notice_bp.post("/messages/<int:message_id>/read")
@jwt_required()
def mark_read_api(message_id):
    user_id = int(get_jwt_identity())
    item = mark_message_read(user_id, message_id)
    return success("已标记已读", item.to_dict())

# 删除消息
@notice_bp.delete("/messages/<int:message_id>")
@jwt_required()
def delete_message_api(message_id):
    user_id = int(get_jwt_identity())
    delete_read_message(user_id, message_id)
    return success("删除成功")
