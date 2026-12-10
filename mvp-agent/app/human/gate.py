# SPDX-License-Identifier: MIT
"""人工确认闸门：模型零审批权。任一红线触发即转人工。"""


def evaluate_human_review(scope, model_data, schema_valid, version_result, link_result):
    """综合判定是否必须转人工。输入异常一律按"需人工"处理（fail-closed）。"""
    reasons = []
    if not scope.get("in_scope"):
        reasons.append("不在试点范围或清单未锁定")
    if model_data is None:
        reasons.append("模型不可用或输出为空")
    if not schema_valid:
        reasons.append("模型输出不符合 schema")
    if not version_result.get("consistent"):
        reasons.append("版本不一致：" + version_result.get("reason", ""))
    if not link_result.get("found"):
        reasons.append("关联编号缺失：" + link_result.get("reason", ""))
    if model_data:
        for ch in model_data.get("changes") or []:
            if ch.get("status") != "已确认":
                reasons.append(f"字段 {ch.get('field', '?')} 状态为 {ch.get('status')}")
                break
    if not reasons:
        reasons.append("正式签认须由业务负责人完成（模型零审批权）")
    return {"required": True, "reasons": reasons, "queue": "转人工"}


def confirm_result(role, action, human_review):
    """业务负责人确认/退回入口（演练只校验权限，不落库）。"""
    from app.auth.deps import check_role_permission
    if action not in ("confirm", "reject"):
        return {"allowed": False, "reason": "未知动作"}
    if not check_role_permission(role, "confirm_version"):
        return {"allowed": False, "reason": "角色无确认版本权限"}
    return {"allowed": True, "reason": "权限通过，待真实签认留痕格式补齐后执行"}
