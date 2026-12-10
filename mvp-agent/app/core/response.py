# SPDX-License-Identifier: MIT
"""统一响应结构：所有接口只返回 {ok, data, error}，不裸露堆栈。"""
from fastapi.responses import JSONResponse


def ok(data):
    return {"ok": True, "data": data, "error": None}


def fail(code, msg, status=400):
    """返回失败响应。code 为机器可读码，msg 不泄露内部路径/堆栈。"""
    return JSONResponse(
        status_code=status,
        content={"ok": False, "data": None, "error": {"code": code, "msg": msg}},
    )
