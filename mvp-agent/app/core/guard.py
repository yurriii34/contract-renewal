# SPDX-License-Identifier: MIT
"""数据红线：写回/自动决策/向真人发安排一律拒绝，代码层无通道。"""
from app.core.config import get

FORBIDDEN_FIELDS = ("writeback", "auto_decide", "send_to_real_person")


def check_guardrails(payload):
    """校验请求是否触碰红线。任一为 True 即拒绝，不进入模型。"""
    violations = [f for f in FORBIDDEN_FIELDS if payload.get(f)]
    if violations:
        return {"ok": False, "violations": violations}
    return {"ok": True, "violations": []}


def mask_pii(text):
    """脱敏：对身份证号、手机号、银行卡号做遮盖（演练用正则，不上真实数据）。"""
    import re
    if not text:
        return ""
    text = re.sub(r"\b\d{17}[\dXx]\b", "***ID***", text)
    text = re.sub(r"\b1[3-9]\d{9}\b", "***PHONE***", text)
    text = re.sub(r"\b\d{16,19}\b", "***CARD***", text)
    return text


def guard_summary():
    return {k: get("guardrails", k) for k in (
        "read_only", "forbid_writeback", "forbid_auto_decide",
        "forbid_send_to_real_person", "pii_mask_required")}
