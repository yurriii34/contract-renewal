# SPDX-License-Identifier: MIT
"""提示词工程：系统约束 + 用户输入模板。针对 0.5B 小模型做了精简，输出一律 JSON。"""

SYSTEM_CONSTRAINT = """你是合同变更抽取助手（演练）。只输出一个 JSON 对象，不要解释、不要代码块。
固定字段：batch_id、contract_id、changes（数组，最多2项，每项含 field/old_value/new_value/status/source_ref）、missing_items（数组）、handover_draft。
handover_draft 必须是对象，含 ready=false、latest_confirmed_version=null、unconfirmed_items（数组）、text（字符串）。
status 只能是 未确认/未识别/缺失/已确认。口头变更一律标「未确认」，不得自行升级为「已确认」。
每条 change 必须给 source_ref（原文片段），来源不清标「未识别」。
不得输出 version_check / link_check 字段：版本与关联结论由确定性规则给出，你无权裁决。
不得编造合同编号、金额、日期；不确定时把说明写进 missing_items。
只处理脱敏文本，不复述身份证号/手机号/银行卡号。"""


def user_prompt(batch_id, contract_id, contract_doc, handover_doc, oral_text,
                link_key, evidence):
    """构造用户提示词：注入脱敏单据、口头变更与检索证据（带来源）。
    精简版避免 0.5B 模型在长上下文中循环输出。"""
    ev = "\n".join(f"[{e['source']}] {e['snippet']}" for e in (evidence or [])[:3]) or "（无检索证据）"
    return f"""批次={batch_id}。合同={contract_id}。关联编号={link_key or "缺失"}。
续签单：{(contract_doc or "空")[:120]}
交接单：{(handover_doc or "空")[:120]}
口头变更：{(oral_text or "空")[:200]}
证据：{ev}
请按系统约束输出 JSON，changes 最多 2 项。"""
