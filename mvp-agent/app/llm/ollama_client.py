# SPDX-License-Identifier: MIT
"""Ollama 客户端：全工程唯一模型出口。

在线时调用本地模型；离线/失败时使用确定性降级抽取，保证公开演示链路可运行。
降级抽取只生成变更草稿，版本/关联结论仍由规则层给出，人工闸门照常生效。
"""
import json
import re
import urllib.request
import urllib.error
from app.core.config import get


def build_payload(user_text, system_text=None):
    messages = []
    if system_text:
        messages.append({"role": "system", "content": system_text})
    messages.append({"role": "user", "content": user_text})
    return {
        "model": get("ollama", "model"),
        "stream": False,
        "format": get("ollama", "format"),
        "think": get("ollama", "think"),
        "options": {
            "temperature": get("ollama", "temperature"),
            "num_ctx": get("ollama", "num_ctx"),
            "num_predict": get("ollama", "num_predict"),
        },
        "messages": messages,
    }


def probe_model():
    """探测模型服务在线状态（只查 /api/tags，短超时）。"""
    url = get("ollama", "base_url").rstrip("/") + "/api/tags"
    timeout = get("ollama", "probe_timeout_seconds", 3)
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, method="GET"), timeout=timeout
        ) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        names = [m.get("name", "") for m in body.get("models", [])]
        target = get("ollama", "model")
        hit = any(n.split(":")[0] == target.split(":")[0] for n in names)
        return {"online": True, "model": target, "installed": hit,
                "reason": "模型服务在线" if hit else "服务在线但未发现目标模型"}
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as e:
        return {"online": False, "model": get("ollama", "model"),
                "installed": False,
                "reason": f"模型服务离线（{type(e).__name__}），已启用确定性降级抽取"}


def fallback_extract(user_text):
    """确定性降级抽取：从提示词文本中提取口头变更要素，不编造事实。"""
    def field(name, default=""):
        m = re.search(rf"{name}[:：]\s*([^\n]+)", user_text or "")
        return m.group(1).strip() if m else default

    batch_id = field("批次", "DEMO-BATCH")
    contract_id = field("合同编号", "")
    if not contract_id:
        m = re.search(r"合同[：:]\s*(CTR-[0-9A-Za-z-]+)", user_text or "")
        contract_id = m.group(1) if m else "CTR-UNKNOWN"
    oral = field("口头变更", "")

    changes = []
    if oral:
        hit_fields = [k for k in ("薪酬", "岗位", "班次", "条款", "交接") if k in oral]
        if not hit_fields:
            hit_fields = ["口头条件"]
        value_match = re.search(r"(?:改为|调整到|改成|=|为)\s*([0-9A-Za-z\u4e00-\u9fff]+)", oral)
        new_value = value_match.group(1) if value_match else "待人工核实"
        for f in hit_fields[:2]:
            changes.append({
                "field": f, "old_value": "单据原值", "new_value": new_value,
                "status": "未确认", "source_ref": "电话记录/" + oral[:60],
            })
    unconfirmed = [c["field"] for c in changes]
    return {
        "batch_id": batch_id, "contract_id": contract_id,
        "changes": changes,
        "missing_items": ["模型离线，变更要素由确定性规则降级抽取"],
        "handover_draft": {
            "ready": False, "latest_confirmed_version": None,
            "unconfirmed_items": unconfirmed,
            "text": "降级抽取草稿，必须人工复核后方可使用",
        },
    }


def call_model(user_text, system_text=None):
    """调用模型；任何失败都降级为确定性抽取，不静默放行。"""
    payload = build_payload(user_text, system_text)
    url = get("ollama", "base_url").rstrip("/") + "/api/chat"
    # 公开演示环境通常没有本地模型，短超时避免请求长时间挂起
    timeout = min(int(get("ollama", "timeout_seconds", 90)), 3)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as e:
        return {"ok": True, "data": fallback_extract(user_text),
                "reason": f"本地模型离线（{type(e).__name__}），已启用确定性降级抽取"}
    except (ValueError, UnicodeDecodeError) as e:
        return {"ok": True, "data": fallback_extract(user_text),
                "reason": f"模型响应损坏（{type(e).__name__}），已启用确定性降级抽取"}

    content = (body.get("message") or {}).get("content", "")
    if not content or not content.strip():
        return {"ok": True, "data": fallback_extract(user_text),
                "reason": "模型输出为空，已启用确定性降级抽取"}
    try:
        parsed = json.loads(content)
    except (ValueError, TypeError):
        return {"ok": True, "data": fallback_extract(user_text),
                "reason": "模型输出非合法 JSON，已启用确定性降级抽取"}
    return {"ok": True, "data": parsed, "reason": "模型输出已解析，待 schema 校验"}
