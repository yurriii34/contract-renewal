# SPDX-License-Identifier: MIT
"""鉴权与会话：登录 issuance、token 解析、角色权限、审计留痕。

MVP 公开演练环境使用进程内会话，口令仅用于演示，禁止用于真实业务。
"""
import secrets
import time
from typing import Annotated
from fastapi import Header
from app.core.config import get

# 演示账号：口令明文仅用于本地/演练，真实系统必须接入企业 SSO 与密钥管理
USERS = {
    "admin": {"password": "Admin@123", "role": "admin", "display": "系统管理员"},
    "user": {"password": "User@123", "role": "user", "display": "业务用户"},
    "ops": {"password": "Ops@123", "role": "auditor", "display": "后台审计"},
}

# 兼容原演练 token（无登录页时脚本使用）
LEGACY_TOKENS = {
    "demo-handler": ("handler", "chen.yue"),
    "demo-legal": ("legal", "li.lawyer"),
    "demo-supervisor": ("supervisor", "wang.manager"),
    "demo-auditor": ("auditor", "zhao.audit"),
}

SESSIONS = {}  # token -> {"username", "role", "display", "expire_at"}
AUDIT_LOG = []  # 进程内审计队列，供后台/管理员查看


class AuthError(Exception):
    def __init__(self, msg):
        self.msg = msg
        super().__init__(msg)


def login(username, password):
    record = USERS.get((username or "").strip())
    if record is None or record["password"] != password:
        return None
    ttl = int(get("auth", "token_ttl_hours", 8)) * 3600
    token = secrets.token_urlsafe(24)
    SESSIONS[token] = {
        "username": username,
        "role": record["role"],
        "display": record["display"],
        "expire_at": time.time() + ttl,
    }
    audit(username, "login", f"角色 {record['role']} 登录成功")
    return {"token": token, "username": username, "role": record["role"],
            "display": record["display"]}


def logout(token):
    removed = SESSIONS.pop(token, None)
    if removed:
        audit(removed["username"], "logout", "主动退出")
    return removed is not None


def check_role_permission(role, permission):
    roles = get("auth", "roles", {}) or {}
    return permission in (roles.get(role) or [])


def resolve_token(token):
    """解析 token。未知、过期一律拒绝。"""
    if not token:
        raise AuthError("无效或缺失的访问令牌")
    session = SESSIONS.get(token)
    if session is not None:
        if session["expire_at"] < time.time():
            SESSIONS.pop(token, None)
            raise AuthError("登录已过期，请重新登录")
        return {"role": session["role"], "username": session["username"],
                "display": session["display"], "token": token}
    if token in LEGACY_TOKENS:
        role, username = LEGACY_TOKENS[token]
        return {"role": role, "username": username, "display": role, "token": token}
    raise AuthError("无效或缺失的访问令牌")


def require(permission):
    """返回一个 FastAPI 依赖：校验 token 具备指定权限。"""
    def checker(
        x_token: Annotated[str | None, Header()] = None,
        authorization: Annotated[str | None, Header()] = None,
    ):
        raw = x_token
        if not raw and authorization and authorization.lower().startswith("bearer "):
            raw = authorization.split(" ", 1)[1].strip()
        user = resolve_token(raw)
        if not check_role_permission(user["role"], permission):
            raise AuthError("角色不具备所需权限：" + permission)
        return user
    return checker


def audit(username, action, detail):
    """审计留痕：演练环境保留在进程内，不写业务数据。"""
    item = {"time": int(time.time()), "username": username,
            "action": action, "detail": detail}
    AUDIT_LOG.append(item)
    if len(AUDIT_LOG) > 200:
        del AUDIT_LOG[:len(AUDIT_LOG) - 200]
    print(f"[AUDIT] {item['time']} {username} {action} {detail}")
    return item
