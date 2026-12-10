# SPDX-License-Identifier: MIT
"""模型输出 schema 校验：输出一律当脏数据，不合规即转人工。"""
REQUIRED_TOP = ["batch_id", "contract_id", "changes", "missing_items", "handover_draft"]
VALID_STATUS = {"已确认", "未确认", "未识别", "缺失"}


def normalize_model_output(payload):
    """把 0.5B 小模型常见的结构偏差归一化到标准 schema（不编造内容）。

    仅做结构归位：顶层散落的 ready/latest_confirmed_version/unconfirmed_items/text
    归入 handover_draft；handover_draft 为字符串时置为 {} 并记入 missing_items。
    内容缺失不补全，仍由 validate_model_output 严格校验后转人工。
    """
    if not isinstance(payload, dict):
        return payload, ["顶层不是对象"]
    notes = []
    draft = payload.get("handover_draft")
    if isinstance(draft, str):
        payload["handover_draft"] = {}
        notes.append("handover_draft 原为字符串，已置空对象")
    if not isinstance(payload.get("handover_draft"), dict):
        payload["handover_draft"] = {}
        notes.append("handover_draft 缺失，已置空对象")
    d = payload["handover_draft"]
    for k in ("ready", "latest_confirmed_version", "unconfirmed_items", "text"):
        if k in payload and k not in d:
            d[k] = payload.pop(k)
            notes.append(f"顶层字段 {k} 已归入 handover_draft")
    if not isinstance(payload.get("missing_items"), list):
        payload["missing_items"] = []
        notes.append("missing_items 不是数组，已置空")
    payload["missing_items"].extend(notes)
    return payload, notes


def validate_model_output(payload):
    """校验模型 JSON 输出。version_check/link_check 不在允许范围——由规则给。"""
    if not isinstance(payload, dict):
        return {"valid": False, "errors": ["顶层不是对象"]}
    errors = []
    for field in REQUIRED_TOP:
        if field not in payload:
            errors.append("缺少字段：" + field)
    changes = payload.get("changes")
    if not isinstance(changes, list):
        errors.append("changes 必须是数组")
    else:
        for i, ch in enumerate(changes):
            if not isinstance(ch, dict):
                errors.append(f"changes[{i}] 不是对象")
                continue
            if ch.get("status") not in VALID_STATUS:
                errors.append(f"changes[{i}].status 非法")
            if not ch.get("source_ref"):
                errors.append(f"changes[{i}] 缺 source_ref（来源位置）")
            if not ch.get("new_value"):
                errors.append(f"changes[{i}] 缺 new_value")
    draft = payload.get("handover_draft")
    if not isinstance(draft, dict):
        errors.append("handover_draft 必须是对象")
    elif draft.get("ready") is True:
        if draft.get("latest_confirmed_version") is None:
            errors.append("ready=true 但无确认版本")
        if draft.get("unconfirmed_items"):
            errors.append("ready=true 但存在未确认项")
    return {"valid": len(errors) == 0, "errors": errors}
