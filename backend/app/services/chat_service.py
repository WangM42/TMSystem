"""聊天：聊天消息、聊天记录等业务逻辑。"""
import json
import os
from urllib import error as urllib_error
from urllib import request as urllib_request

from flask_bcrypt import generate_password_hash

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.chat import ChatMessage
from app.models.team import TeamMember
from app.models.user import User

# 获取学生团队ID
def _resolve_team_id_for_student(user_id):
    binding = TeamMember.query.filter_by(user_id=user_id).first()
    if not binding:
        raise BusinessError("你尚未加入团队，无法进入团队交流", 400)
    return binding.team_id

# 获取或创建百事通用户
def _get_or_create_bot_user():
    # 获取百事通用户
    bot = User.query.filter_by(username="bot_baishitong").first()
    # 如果百事通用户存在，则返回百事通用户
    if bot:
        return bot
    # 创建百事通用户
    bot = User(
        username="bot_baishitong",
        student_no="bot_baishitong",
        name="百事通",
        password=generate_password_hash("bot_baishitong").decode("utf-8"),
        role="teacher",
        is_active=False,
    )
    # 添加百事通用户到数据库
    db.session.add(bot)
    db.session.commit()
    return bot

# 调用DeepSeek API获取回答
def _call_deepseek_reply(prompt_text):
    # 获取DeepSeek API密钥
    api_key = (os.getenv("DEEPSEEK_API_KEY") or os.getenv("DEEPSEEK_API_KEY2") or "").strip()
    if not api_key:
        return "百事通暂未配置（缺少 DEEPSEEK_API_KEY 或 DEEPSEEK_API_KEY2），请联系管理员配置后再试。"
    base_url = (os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/")
    model = (os.getenv("DEEPSEEK_MODEL") or "deepseek-chat").strip()
    timeout = int(os.getenv("DEEPSEEK_TIMEOUT_SECONDS", "30"))
    # 创建请求负载
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是实训项目管理系统中的助手“百事通”，回答要简洁、准确、中文输出。",
            },
            {"role": "user", "content": prompt_text},
        ],
        "temperature": 0.7,
    }
    # 创建请求
    req = urllib_request.Request(
        url=f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    # 尝试读取响应
    try:
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
        # 解析响应数据
        data = json.loads(raw)
        # 获取回答
        choices = data.get("choices") or []
        # 如果回答为空，则返回提示
        if not choices:
            return "百事通暂时没有生成回答，请稍后重试。"
        # 获取回答内容
        content = ((choices[0] or {}).get("message") or {}).get("content") or ""
        # 如果回答内容为空，则返回提示
        return content.strip() or "百事通暂时没有生成回答，请稍后重试。"
    except urllib_error.HTTPError as exc:
        # 读取响应数据
        detail = exc.read().decode("utf-8", errors="ignore")
        # 返回提示
        return f"百事通调用失败（HTTP {exc.code}）：{detail[:200]}"
    except Exception as exc:
        # 返回提示
        return f"百事通调用失败：{str(exc)}"

# 尝试回复百事通
def _try_reply_baishitong(scope, team_id, content):
    # 内容不包含@百事通，则返回None
    if "@百事通" not in (content or ""):
        # 返回None
        return None
    # 清理内容
    cleaned = (content or "").replace("@百事通", "").strip()
    # 清理内容为空，则设置为默认内容
    if not cleaned:
        cleaned = "请介绍你可以帮助我做什么。"
    # 调用DeepSeek API获取回答
    answer = _call_deepseek_reply(cleaned)
    # 获取百事通用户
    bot = _get_or_create_bot_user()
    # 创建聊天消息
    reply = ChatMessage(scope=scope, team_id=team_id, sender_id=bot.id, content=answer)
    # 添加聊天消息到数据库
    db.session.add(reply)
    # 提交事务
    db.session.commit()
    # 返回聊天消息
    return reply

# 发送聊天消息
def post_chat_message(user_id, scope, content):
    # 清理范围
    scope = (scope or "").strip()
    # 清理内容
    text = (content or "").strip()
    # 范围无效，则抛出错误
    if scope not in {"all", "team"}:
        raise BusinessError("交流范围无效", 400)
    # 内容为空，则抛出错误
    if not text:
        raise BusinessError("消息内容不能为空", 400)
    # 内容长度超过1000字，则抛出错误
    if len(text) > 1000:
        raise BusinessError("消息内容不能超过1000字", 400)

    # 获取团队ID
    team_id = None
    # 范围为团队，则获取团队ID
    if scope == "team":
        team_id = _resolve_team_id_for_student(user_id)
    # 创建聊天消息
    message = ChatMessage(scope=scope, team_id=team_id, sender_id=user_id, content=text)
    # 添加聊天消息到数据库
    db.session.add(message)
    # 提交事务
    db.session.commit()
    # 尝试回复百事通
    _try_reply_baishitong(scope=scope, team_id=team_id, content=text)
    return message

# 获取聊天消息
def list_chat_messages(user_id, scope, limit=100):
    # 清理范围
    scope = (scope or "").strip()
    # 范围无效
    if scope not in {"all", "team"}:
        raise BusinessError("交流范围无效", 400)
    # 清理限制
    limit = max(1, min(int(limit or 100), 200))
    # 创建查询
    query = ChatMessage.query.filter_by(scope=scope)
    # 范围为团队，则添加团队ID过滤
    if scope == "team":
        team_id = _resolve_team_id_for_student(user_id)
        query = query.filter_by(team_id=team_id)
    # 获取聊天消息列表
    rows = query.order_by(ChatMessage.created_at.desc()).limit(limit).all()
    # 反转聊天消息列表
    rows.reverse()
    # 创建结果列表
    result = []
    # 遍历聊天消息列表
    for msg in rows:
        # 获取用户
        user = User.query.get(msg.sender_id)
        # 创建字典
        item = msg.to_dict()
        # 设置发送者姓名
        item["sender_name"] = (user.name or user.username) if user else "未知用户"
        # 设置发送者头像URL
        item["sender_avatar_url"] = f"/api/auth/avatar/{user.id}" if user and user.avatar_path else ""
        # 添加字典到结果列表
        result.append(item)
    # 返回结果列表
    return result
