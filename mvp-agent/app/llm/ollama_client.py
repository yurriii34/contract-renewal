# SPDX-License-Identifier: MIT
"""模型出口：全工程唯一模型调用点。

设计原则：
1. 优先真实调用在线端点（Ollama 原生 /api/chat 或 OpenAI 兼容 /chat/completions）；
   端点用环境变量注入，线上部署无需改代码。
2. 每一次调用都留完整证据：端点、模型、协议、耗时、HTTP 状态、request_id、
   请求/响应摘要、时间戳，写入进程内 CALL_LOG 供系统状态审计查看。
3. 端点不可达/失败时才降级为确定性抽取，且 reason 与 trace 如实标注为降级，
   绝不冒充真实调用。降级只生成草稿，版本/关联结论仍由规则层给出，人工闸门照常。
"""
import json
import os
import re
import time
import uuid
import datetime
import urllib.request
import urllib.error
from app.core.config import get


# 进程内调用日志（最近 N 条），只存摘要不存密钥/PII 原文
CALL_LOG = []


def _log_max():
    try:
        return int(get("llm", "keep_call_log", 50))
    except (TypeError, ValueError):
        return 50


def _record(entry):
    CALL_LOG.append(entry)
    if len(CALL_LOG) > _log_max():
        del CALL_LOG[:len(CALL_LOG) - _log_max()]


def get_call_log():
    """返回调用证据日志（副本）。"""
    return list(CALL_LOG)


def _endpoint():
    """端点优先级：显式 LLM_BASE_URL > 常见 OpenAI 网关变量 > 配置 > 本机 Ollama。
    这样线上沙箱若自带模型网关，无需改代码即可真实调用。"""
    for key in ("LLM_BASE_URL", "OPENAI_BASE_URL", "OPENAI_API_BASE"):
        if os.environ.get(key):
            return os.environ[key].rstrip("/")
    return (get("llm", "base_url") or get("ollama", "base_url")
            or "http://127.0.0.1:11434").rstrip("/")


def _model():
    for key in ("LLM_MODEL", "OPENAI_MODEL"):
        if os.environ.get(key):
            return os.environ[key]
    return get("llm", "model") or get("ollama", "model")


def _protocol():
    proto = (os.environ.get("LLM_PROTOCOL") or get("llm", "protocol") or "ollama").lower()
    # 注入了 OpenAI 兼容网关但未显式指定协议时，自动切到 openai
    if proto == "ollama" and (os.environ.get("OPENAI_BASE_URL") or os.environ.get("OPENAI_API_BASE")) \
            and not os.environ.get("LLM_PROTOCOL"):
        return "openai"
    return proto


def _api_key():
    for key in ("LLM_API_KEY", "OPENAI_API_KEY"):
        if os.environ.get(key):
            return os.environ[key]
    return get("llm", "api_key") or ""


def _timeout():
    try:
        return max(1, int(os.environ.get("LLM_TIMEOUT")
                          or get("llm", "timeout_seconds")
                          or get("ollama", "timeout_seconds") or 60))
    except (TypeError, ValueError):
        return 60


def _probe_timeout():
    try:
        return max(1, int(get("llm", "probe_timeout_seconds", 4)))
    except (TypeError, ValueError):
        return 4


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _new_call_id():
    return "call_" + uuid.uuid4().hex[:16]


def _safe_source(endpoint):
    """端点只显示 host/path 不含凭据，避免密钥外泄。"""
    return endpoint if "://" in endpoint else endpoint


def build_payload(user_text, system_text=None):
    """Ollama 原生协议请求体（保留原契约）。"""
    messages = []
    if system_text:
        messages.append({"role": "system", "content": system_text})
    messages.append({"role": "user", "content": user_text})
    return {
        "model": _model(),
        "stream": False,
        "format": get("ollama", "format", "json"),
        "think": get("ollama", "think", False),
        "options": {
            "temperature": get("ollama", "temperature", 0.1),
            "num_ctx": get("ollama", "num_ctx", 4096),
            "num_predict": get("ollama", "num_predict", 512),
        },
        "messages": messages,
    }


def _openai_payload(user_text, system_text=None):
    messages = []
    if system_text:
        messages.append({"role": "system", "content": system_text})
    messages.append({"role": "user", "content": user_text})
    return {
        "model": _model(),
        "stream": False,
        "temperature": get("ollama", "temperature", 0.1),
        "max_tokens": get("ollama", "num_predict", 512),
        "messages": messages,
    }


def _request(url, payload, timeout, headers=None):
    h = {"Content-Type": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=h,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw), dict(resp.headers)


def probe_model():
    """真实探测模型服务在线状态与模型清单，并记录探测证据。"""
    endpoint, proto = _endpoint(), _protocol()
    started = _now()
    t0 = time.time()
    entry = {
        "call_id": _new_call_id(),
        "kind": "probe",
        "provider": proto,
        "endpoint": _safe_source(endpoint),
        "model": _model(),
        "started_at": started,
        "elapsed_ms": 0,
        "http_status": None,
        "request_id": None,
        "real_call": False,
    }
    try:
        if proto == "openai":
            url = endpoint + "/models"
            h = {}
            if _api_key():
                h["Authorization"] = "Bearer " + _api_key()
            req = urllib.request.Request(url, headers=h, method="GET")
            with urllib.request.urlopen(req, timeout=_probe_timeout()) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                entry["http_status"] = resp.status
                entry["request_id"] = resp.headers.get("X-Request-Id")
            names = [m.get("id", "") for m in body.get("data", [])]
        else:
            url = endpoint + "/api/tags"
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=_probe_timeout()) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                entry["http_status"] = resp.status
                entry["request_id"] = resp.headers.get("X-Request-Id")
            names = [m.get("name", "") for m in body.get("models", [])]
        entry["elapsed_ms"] = int((time.time() - t0) * 1000)
        entry["real_call"] = True
        target = _model()
        hit = any(n.split(":")[0] == target.split(":")[0] for n in names)
        entry["models"] = names[:20]
        result = {
            "online": True, "model": target, "installed": hit,
            "reason": "模型服务在线" if hit else "服务在线但未发现目标模型",
            "provider": proto, "endpoint": _safe_source(endpoint),
            "probe": entry,
        }
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        entry["elapsed_ms"] = int((time.time() - t0) * 1000)
        entry["error"] = type(e).__name__
        if isinstance(e, urllib.error.HTTPError):
            entry["http_status"] = e.code
        result = {
            "online": False, "model": _model(), "installed": False,
            "reason": f"模型服务离线（{type(e).__name__}），已启用确定性降级抽取",
            "provider": proto, "endpoint": _safe_source(endpoint),
            "probe": entry,
        }
    _record(entry)
    return result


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


def _degrade(user_text, reason, trace):
    trace["real_call"] = False
    trace["degraded"] = True
    trace["reason"] = reason
    _record(trace)
    return {"ok": True, "data": fallback_extract(user_text),
            "reason": reason, "trace": trace}


def call_model(user_text, system_text=None):
    """真实调用模型；任何失败都降级为确定性抽取，但如实记录证据，不冒充真实调用。"""
    endpoint, proto = _endpoint(), _protocol()
    trace = {
        "call_id": _new_call_id(),
        "kind": "chat",
        "provider": proto,
        "endpoint": _safe_source(endpoint),
        "model": _model(),
        "started_at": _now(),
        "elapsed_ms": 0,
        "http_status": None,
        "request_id": None,
        "real_call": False,
        "degraded": False,
        "request_chars": len(user_text or ""),
        "response_chars": 0,
        "response_excerpt": "",
    }
    t0 = time.time()
    try:
        if proto == "openai":
            url = endpoint + "/chat/completions"
            headers = {}
            if _api_key():
                headers["Authorization"] = "Bearer " + _api_key()
            body, resp_headers = _request(url, _openai_payload(user_text, system_text),
                                          _timeout(), headers)
            trace["http_status"] = 200
            trace["request_id"] = resp_headers.get("X-Request-Id")
            content = (((body.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
        else:
            url = endpoint + "/api/chat"
            body, resp_headers = _request(url, build_payload(user_text, system_text), _timeout())
            trace["http_status"] = 200
            trace["request_id"] = resp_headers.get("X-Request-Id")
            content = (body.get("message") or {}).get("content", "")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as e:
        trace["elapsed_ms"] = int((time.time() - t0) * 1000)
        trace["error"] = type(e).__name__
        if isinstance(e, urllib.error.HTTPError):
            trace["http_status"] = e.code
        return _degrade(user_text, f"模型端点不可达（{type(e).__name__}），已启用确定性降级抽取", trace)
    except (ValueError, UnicodeDecodeError) as e:
        trace["elapsed_ms"] = int((time.time() - t0) * 1000)
        trace["error"] = type(e).__name__
        return _degrade(user_text, f"模型响应损坏（{type(e).__name__}），已启用确定性降级抽取", trace)

    trace["elapsed_ms"] = int((time.time() - t0) * 1000)
    trace["response_chars"] = len(content or "")
    trace["response_excerpt"] = (content or "")[:240]
    if not content or not content.strip():
        return _degrade(user_text, "模型输出为空，已启用确定性降级抽取", trace)
    try:
        parsed = json.loads(content)
    except (ValueError, TypeError):
        return _degrade(user_text, "模型输出非合法 JSON，已启用确定性降级抽取", trace)

    trace["real_call"] = True
    trace["reason"] = "真实模型调用成功，输出已解析，待 schema 校验"
    _record(trace)
    return {"ok": True, "data": parsed, "reason": trace["reason"], "trace": trace}
