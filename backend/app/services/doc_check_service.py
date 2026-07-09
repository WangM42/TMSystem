"""文档查重：docx/txt 抽文本 + 字符级 5-gram + Jaccard 相似度。"""
import hashlib
import json
import os
import re
from datetime import datetime
from uuid import uuid4

from docx import Document
from flask import current_app

from app.common.exception import BusinessError
from app.extensions.database import db
from app.models.doc_check import DocCheckDoc
from app.models.user import User
from app.utils.upload_util import validate_upload_file

# 单文件最大体积（20MB）
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024
# shingle 大小
SHINGLE_SIZE = 5
# 极短文本阈值（提示信息）
SHORT_TEXT_THRESHOLD = 50

# 必须教师或管理员
def _must_teacher_or_admin(user_id):
    user = User.query.get(user_id)
    if not user or user.role not in {"teacher", "admin"}:
        raise BusinessError("仅教师或管理员可操作文档查重", 403)
    return user

# 确保存储目录
def _ensure_storage_dir(sub="library"):
    # 拼接上传目录路径
    base = os.path.join(current_app.root_path, "uploads", "doc_check", sub)
    # 创建目录
    os.makedirs(base, exist_ok=True)
    return base

# 解码文本字节
def _decode_text_bytes(data):
    # 尝试解码为 utf-8，失败则尝试 gb18030
    for enc in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            # 将 bytes 解码为指定编码的字符串
            return data.decode(enc)
        # 解码失败，则尝试下一种编码
        except UnicodeDecodeError:
            continue
    # 所有解码都失败，则返回空字符串
    return data.decode("utf-8", errors="ignore")

# 提取 txt 文本
def _extract_text_txt(file_path):
    # 打开文件并读取内容
    with open(file_path, "rb") as fh:
        # 解码文本字节
        return _decode_text_bytes(fh.read())

# 查看文件签名
def _peek_signature(file_path, n=8):
    try:
        # 读取文件前 n 个字节
        with open(file_path, "rb") as fh:
            return fh.read(n)
    # 文件读取失败，则返回空 bytes
    except OSError:
        return b""

# 提取 docx 文本
def _extract_text_docx(file_path):
    # 查看文件签名
    sig = _peek_signature(file_path, 8)
    # 文件签名以 "\xd0\xcf\x11\xe0" 开头（旧版 .doc 文件），则抛出错误
    if sig.startswith(b"\xd0\xcf\x11\xe0"):
        raise BusinessError(
            "上传的实际是旧版 .doc 文件（OLE2 格式），请用 Word/WPS 另存为 .docx 后重试",
            400,
        )
    # 文件签名不是以 "PK" 开头，则抛出错误
    if not sig.startswith(b"PK"):
        raise BusinessError(
            "docx 文件解析失败：不是有效的 .docx 容器，请检查文件是否损坏或扩展名是否正确",
            400,
        )
    try:
        # 使用 python-docx 读取文档
        doc = Document(file_path)
    except Exception as exc:
        # 记录完整异常日志
        current_app.logger.exception("docx 解析失败：%s", exc)
        # 抛出业务异常给前端
        raise BusinessError(f"docx 文件解析失败：{exc}", 400) from exc
    # 保存提取出的文本内容
    parts = []
    # 提取正文段落
    for p in doc.paragraphs:
        # 获取段落文本
        text = p.text or ""
        # 过滤空内容
        if text:
            parts.append(text)
    # 提取表格中的文本
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                 # 获取单元格文本
                text = cell.text or ""
                # 过滤空内容
                if text:
                    parts.append(text)
    # 用换行拼接所有文本
    return "\n".join(parts)

# 提取文本
def _extract_text(file_path, original_name):
    # 获取文件扩展名
    ext = os.path.splitext(original_name or file_path)[1].lower()
    # 如果扩展名是 .txt，则提取 txt 文本
    if ext == ".txt":
        return _extract_text_txt(file_path)
    # 如果扩展名是 .docx，则提取 docx 文本
    if ext == ".docx":
        return _extract_text_docx(file_path)
    raise BusinessError("仅支持 .docx 与 .txt", 400)


# 把所有标点、空格、换行、特殊符号统一替换掉（除了中英文与数字）
_NORMALIZE_RE = re.compile(r"[^0-9a-zA-Z\u4e00-\u9fff]+")

#文本标准化
def _normalize(text):
    return _NORMALIZE_RE.sub("", (text or "").lower())

# 生成 shingles（哈希指纹）
def _shingles(norm_text, n=SHINGLE_SIZE):
    # 文本为空，返回空集合
    if not norm_text:
        return set()
    # 文本长度小于 shingle 大小
    if len(norm_text) < n:
        # 直接对整个文本做一次 hash，避免无法切片
        return {_hash_token(norm_text)}
    out = set()
    # 遍历文本，生成 shingles
    for i in range(len(norm_text) - n + 1):
        # 对每个切片做 hash，加入集合
        out.add(_hash_token(norm_text[i : i + n]))
    return out

# 对字符串做 hash
def _hash_token(s):
    return int.from_bytes(
        # 使用 blake2b 算法对字符串做 hash
        hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(),
        # 使用 big 字节序
        byteorder="big",
        # 生成无符号整数（避免负数）
        signed=False,
    )

# 计算 Jaccard 相似度
def _jaccard(a, b):
    #  a 或 b 为空，返回 0.0
    if not a or not b:
        return 0.0
    # 计算交集大小（共同 shingle 数量）
    inter = len(a & b)
    # 交集为 0，返回 0.0
    if inter == 0:
        return 0.0
    # 计算并集大小（所有 shingle 数量）
    union = len(a | b)
    # 返回 Jaccard 相似度（Jaccard 相似度公式：交集 / 并集）
    return inter / float(union)


# 计算包含相似度
def _containment(a, b):
    # a 为空，无法计算包含关系
    if not a:
        return 0.0
    # 计算交集（a 和 b 的共同元素）
    inter = len(a & b)
    # 没有交集->完全不相似
    if inter == 0:
        return 0.0
    # 包含度公式：交集 / A 的大小
    return inter / float(len(a))


# 计算百分比    
def _pct(x):
    # 将浮点数转换为百分比，保留两位小数
    return round(float(x) * 100.0, 2)

# 文件上传 + 解析 + 查重前处理
def _process_file_storage(file_storage, save_dir):
    #校验文件是否存在
    if not file_storage or not file_storage.filename:
        raise BusinessError("请上传文件", 400)
    # 获取文件扩展名
    ext = os.path.splitext(file_storage.filename)[1].lower()
    # 文件类型限制（只允许 docx / txt）
    if ext not in {".docx", ".txt"}:
        raise BusinessError("仅支持 .docx 与 .txt 文件", 400)
    # 文件大小限制（20MB）
    if file_storage.content_length and file_storage.content_length > MAX_FILE_SIZE_BYTES:
        raise BusinessError("文件过大，不能超过 20MB", 400)
    # 调用通用文件验证函数（内部 secure_filename 处理中文文件名）
    validate_upload_file(file_storage, allowed_exts=None)
    # 生成唯一文件名（时间戳 + 随机字符串）
    unique = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{uuid4().hex[:8]}{ext}"
    # 拼接保存路径
    file_path = os.path.join(save_dir, unique)
    # 保存文件到指定路径
    file_storage.save(file_path)

    # 再次校验实际文件大小（防止伪造 content_length）
    file_size = os.path.getsize(file_path)
    # 文件大小超过限制，则删除文件并抛出错误
    if file_size > MAX_FILE_SIZE_BYTES:
        try:
            os.remove(file_path)
        except OSError:
            pass
        raise BusinessError("文件过大，不能超过 20MB", 400)

    try:
        # 提取文本内容（docx / txt 解析）
        text = _extract_text(file_path, file_storage.filename)
    except BusinessError:
        # 解析失败则删除已保存文件，避免垃圾文件堆积
        _safe_delete(file_path)
        raise
    # 文本标准化
    norm = _normalize(text)
    # 生成 shingles（哈希指纹）
    shingles = _shingles(norm)
    # 返回处理结果
    return {
        "file_path": file_path,
        "file_size": file_size,
        "mime_type": file_storage.mimetype or "",
        "original_name": file_storage.filename,
        "normalized_text": norm,
        "word_count": len(norm),
        "shingles": shingles,
        "is_short": len(norm) < SHORT_TEXT_THRESHOLD,
    }


# 查询文档（临时目录）处理：处理完即删
def _process_query_file(file_storage):
    # 获取临时目录
    tmp_dir = _ensure_storage_dir("_query")
    # 处理文件
    info = _process_file_storage(file_storage, tmp_dir)
    return info


def _process_existing_query_file(file_path, original_name, mime_type=""):
    ext = os.path.splitext(original_name or file_path)[1].lower()
    if ext not in {".docx", ".txt"}:
        raise BusinessError("仅支持 .docx 与 .txt 文件查重", 400)
    if not file_path or not os.path.isfile(file_path):
        raise BusinessError("待查重文件不存在", 404)
    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE_BYTES:
        raise BusinessError("文件过大，不能超过 20MB", 400)
    text = _extract_text(file_path, original_name)
    norm = _normalize(text)
    shingles = _shingles(norm)
    return {
        "file_path": file_path,
        "file_size": file_size,
        "mime_type": mime_type or "",
        "original_name": original_name or os.path.basename(file_path),
        "normalized_text": norm,
        "word_count": len(norm),
        "shingles": shingles,
        "is_short": len(norm) < SHORT_TEXT_THRESHOLD,
    }


# 安全删除文件
def _safe_delete(path):
    if not path:
        return
    try:
        if os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


# 查询文档库
def list_library_docs(operator_id, page=1, page_size=10):
    # 校验用户权限
    _must_teacher_or_admin(operator_id)
    # 查询文档库
    pagination = (
        DocCheckDoc.query.order_by(DocCheckDoc.created_at.desc(), DocCheckDoc.id.desc())
        .paginate(page=page, per_page=page_size, error_out=False)
    )
    result = []
    for r in pagination.items:
        # 转换为字典
        item = r.to_dict()
        # 获取上传者
        uploader = User.query.get(r.uploaded_by) if r.uploaded_by else None
        # 设置上传者名称
        item["uploader_name"] = (uploader.name or uploader.username) if uploader else ""
        result.append(item)
    return {
        "items": result,
        "list": result,
        "rows": result,
        "page": pagination.page,
        "page_size": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
    }

# 上传文档到库
def upload_library_doc(operator_id, file_storage, title=""):
    # 校验用户权限
    operator = _must_teacher_or_admin(operator_id)
    # 获取存储目录
    save_dir = _ensure_storage_dir("library")
    # 文件上传 + 解析 + 预处理（文本提取/标准化/shingles）
    info = _process_file_storage(file_storage, save_dir)
    # 使用标准化文本生成内容哈希
    content_hash = hashlib.sha256(info["normalized_text"].encode("utf-8")).hexdigest()
    # 检查是否已有相同内容文档
    existed = DocCheckDoc.query.filter_by(content_hash=content_hash).first()
    # 已存在相同内容文档，则删除临时文件并抛出错误
    if existed:
        _safe_delete(info["file_path"])
        raise BusinessError(f"文档库中已存在相同内容文档：{existed.title}", 400)
    # 设置文档标题
    final_title = (title or "").strip() or os.path.splitext(info["original_name"])[0] or "未命名"
    # 创建文档对象
    doc = DocCheckDoc(
        title=final_title[:255],
        original_name=info["original_name"][:255],
        file_path=info["file_path"],
        file_size=info["file_size"],
        mime_type=info["mime_type"] or None,
        content_hash=content_hash,
        word_count=info["word_count"],
        shingle_count=len(info["shingles"]),
        shingles_json=json.dumps(sorted(info["shingles"])),
        uploaded_by=operator.id,
    )
    db.session.add(doc)
    db.session.commit()
    return doc

# 删除文档库文档
def delete_library_doc(operator_id, doc_id):
    # 校验用户权限
    _must_teacher_or_admin(operator_id)
    # 获取文档
    doc = DocCheckDoc.query.get(doc_id)
    # 文档不存在，则抛出错误
    if not doc:
        raise BusinessError("文档不存在", 404)
    # 获取文件路径
    file_path = doc.file_path
    # 删除文档
    db.session.delete(doc)
    db.session.commit()
    _safe_delete(file_path)


def _build_doc_check_result(info):
    # 获取 shingles
    query_shingles = info["shingles"]
    # 获取 shingles 数量
    query_count = len(query_shingles)

    matches = []
    # 只有当文本足够长时才进行查重（避免误判）
    if query_count > 0:
        # 获取文档库所有文档
        rows = DocCheckDoc.query.order_by(DocCheckDoc.id.asc()).all()
        for r in rows:
            try:
                # 加载文档库文档的 shingles
                arr = json.loads(r.shingles_json or "[]")
            except json.JSONDecodeError:
                arr = []
            # 转换为集合（保证可做交集运算）
            doc_shingles = set(int(x) for x in arr)
            # 文档库文档的 shingles 为空，则跳过
            if not doc_shingles:
                continue
            # 计算交集
            inter = len(query_shingles & doc_shingles)
            # 交集为 0，完全不相似
            if inter == 0:
                continue
            # 计算并集
            union = len(query_shingles | doc_shingles)
            # 计算 Jaccard 相似度
            jacc = inter / float(union) if union else 0.0
            # 查询文本覆盖率（query被覆盖程度）
            cov_q = inter / float(query_count) if query_count else 0.0
            # 文档库文档覆盖率（doc被覆盖程度）
            cov_d = inter / float(r.shingle_count) if r.shingle_count else 0.0
            # 添加匹配结果
            matches.append(
                {
                    "doc_id": r.id,
                    "title": r.title,
                    "original_name": r.original_name,
                    "shingle_count": r.shingle_count,
                    "common_count": inter,
                    "similarity_pct": _pct(jacc),
                    "query_overlap_pct": _pct(cov_q),
                    "doc_overlap_pct": _pct(cov_d),
                    "created_at": r.created_at.isoformat() if r.created_at else "",
                }
            )
    # 按相似度排序
    matches.sort(key=lambda x: x["similarity_pct"], reverse=True)
    # 获取最大相似度
    max_sim = matches[0]["similarity_pct"] if matches else 0.0

    # 生成查重摘要
    summary = {
        "query_original_name": info["original_name"],
        "query_word_count": info["word_count"],
        "query_shingle_count": query_count,
        "is_short": info["is_short"],
        "library_total": DocCheckDoc.query.count(),
        "matched_count": len(matches),
        "max_similarity_pct": max_sim,
        "short_text_note": "文本过短，结果仅供参考" if info["is_short"] else "",
    }
    return {"summary": summary, "matches": matches}


# 文档查重
def run_doc_check(operator_id, file_storage):
    _must_teacher_or_admin(operator_id)
    # 处理上传的“待检测文档”
    info = _process_query_file(file_storage)
    try:
        return _build_doc_check_result(info)
    finally:
        # 删除临时文件
        _safe_delete(info["file_path"])


def run_doc_check_existing_file(operator_id, file_path, original_name, mime_type=""):
    _must_teacher_or_admin(operator_id)
    info = _process_existing_query_file(file_path, original_name, mime_type)
    return _build_doc_check_result(info)


# 清理临时文件
def cleanup_query_tmp():
    # 获取临时目录
    try:
        tmp_dir = _ensure_storage_dir("_query")
        # 遍历临时目录
        for name in os.listdir(tmp_dir):
            # 删除文件
            _safe_delete(os.path.join(tmp_dir, name))
    except OSError:
        pass


# 导出所有函数
__all__ = [
    "list_library_docs",
    "upload_library_doc",
    "delete_library_doc",
    "run_doc_check",
    "run_doc_check_existing_file",
    "cleanup_query_tmp",
]
