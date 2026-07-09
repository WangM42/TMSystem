"""公告：公告发布、查看、删除等业务逻辑。"""
from datetime import datetime

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.notice import Notice, SiteMessage
from app.models.user import User

# 发布公告
def publish_notice(sender_id, payload):
    # 获取发送者
    sender = User.query.get(sender_id)
    # 发送者不存在
    if not sender or sender.role not in {"teacher", "admin"}:
        raise BusinessError("仅教师/管理员可发布公告", 403)
    # 清理标题
    title = (payload.get("title") or "").strip()
    # 清理内容
    content = (payload.get("content") or "").strip()
    # 清理目标角色
    target_role = (payload.get("target_role") or "student").strip()
    # 标题为空
    if not title:
        raise BusinessError("公告标题不能为空", 400)
    # 内容为空
    if not content:
        raise BusinessError("公告内容不能为空", 400)
    # 目标角色不正确
    if target_role not in {"student", "teacher", "admin", "all"}:
        raise BusinessError("target_role 参数不正确", 400)
    # 创建公告
    notice = Notice(title=title, content=content, sender_id=sender_id, target_role=target_role)
    # 添加公告到数据库
    db.session.add(notice)
    # 提交事务
    db.session.flush()
    # 获取用户查询
    user_query = User.query
    # 目标角色不为全体，则过滤用户
    if target_role != "all":
        # 过滤用户
        user_query = user_query.filter(User.role == target_role)
    # 获取用户列表
    users = user_query.all()
    # 遍历用户
    for user in users:
        if user.id == sender_id:
            continue
        db.session.add(SiteMessage(user_id=user.id, notice_id=notice.id, is_read=False))
    db.session.commit()
    return notice

# 获取公告列表
def list_notices():
    return [n.to_dict() for n in Notice.query.order_by(Notice.id.desc()).all()]

# 获取我的消息
def list_my_messages(user_id):
    # 获取消息列表
    rows = (
        db.session.query(SiteMessage, Notice)
        # 连接公告
        .join(Notice, Notice.id == SiteMessage.notice_id)
        .filter(SiteMessage.user_id == user_id)
        .order_by(SiteMessage.id.desc())
        .all()
    )
    return [
        {
            "message_id": msg.id,
            "is_read": bool(msg.is_read),
            "read_at": msg.read_at.isoformat() if msg.read_at else "",
            "notice": notice.to_dict(),
        }
        for msg, notice in rows
    ]

# 获取未读消息数量
def unread_message_count(user_id):
    return SiteMessage.query.filter_by(user_id=user_id, is_read=False).count()

# 标记消息已读
def mark_message_read(user_id, message_id):
    # 获取消息
    msg = SiteMessage.query.filter_by(id=message_id, user_id=user_id).first()
    # 消息不存在
    if not msg:
        raise BusinessError("消息不存在", 404)
    # 消息未读，则标记为已读
    if not msg.is_read:
        # 标记为已读
        msg.is_read = True
        # 设置阅读时间
        msg.read_at = datetime.utcnow()
        db.session.commit()
    return msg

# 删除已读消息
def delete_read_message(user_id, message_id):
    # 获取消息
    msg = SiteMessage.query.filter_by(id=message_id, user_id=user_id).first()
    # 消息不存在
    if not msg:
        raise BusinessError("消息不存在", 404)
    # 消息未读
    if not msg.is_read:
        raise BusinessError("仅已读消息允许删除", 400)
    db.session.delete(msg)
    db.session.commit()
