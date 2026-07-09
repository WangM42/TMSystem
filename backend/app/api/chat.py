from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity

from app.common.decorators import role_required
from app.common.response import success
from app.services.chat_service import list_chat_messages, post_chat_message

chat_bp = Blueprint("chat", __name__, url_prefix="/api/chat")

# 获取聊天记录
@chat_bp.get("/messages")
@role_required("admin", "teacher", "student")
def list_messages_api():
    # 获取用户ID
    user_id = int(get_jwt_identity())
    # 获取范围（全部、团队）
    scope = (request.args.get("scope") or "all").strip()
    # 获取限制
    limit = request.args.get("limit", 100)
    # 获取聊天记录
    data = list_chat_messages(user_id, scope, limit=limit)
    # 返回成功信息
    return success("查询成功", data)

# 发送聊天消息
@chat_bp.post("/messages")
@role_required("admin", "teacher", "student")
def post_message_api():
    user_id = int(get_jwt_identity())
    payload = request.get_json(silent=True) or {}
    msg = post_chat_message(user_id, payload.get("scope"), payload.get("content"))
    return success("发送成功", msg.to_dict())
