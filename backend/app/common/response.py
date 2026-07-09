"""统一 JSON 响应格式，与前端 axios 拦截器约定字段 code / message / data。"""
from flask import jsonify


def success(message="success", data=None, code=200):
    """业务成功：HTTP 状态码默认 200，可与业务 code 一致。"""
    return jsonify({"code": code, "message": message, "data": data}), code


def fail(message="fail", code=400, data=None):
    """业务或校验失败：HTTP 状态与 body 内 code 保持一致便于前端分支处理。"""
    return jsonify({"code": code, "message": message, "data": data}), code
