# SPDX-License-Identifier: MIT
"""知识图谱适配层：合同事实 + 关联编号 + 试点范围，全部只读。"""
from app.core.config import get
from app.knowledge.store import get_fact, resolve_links


def get_contract_facts(contract_id):
    """按合同编号查询硬条件事实（只读）。未命中返回 None。"""
    fact = get_fact(contract_id)
    if fact is None:
        return None
    a = fact["attrs"]
    return {
        "hard_conditions": list(a.get("hard_conditions", [])),
        "rule_version": a.get("rule_version"),
        "source": fact["source"],
        "link_key": a.get("link_key"),
        "client": a.get("client"),
    }


def resolve_by_link(link_key):
    return resolve_links(link_key)


def in_pilot(contract_id):
    """判断合同是否在已锁定的试点清单。清单为空=整批暂停，不默认放行。"""
    ids = get("pilot", "contract_list") or []
    if not ids:
        return {"locked": False, "in_scope": False, "reason": "试点合同清单未锁定，整批暂停"}
    hit = contract_id in ids
    return {
        "locked": True,
        "in_scope": hit,
        "reason": "命中试点清单" if hit else "不在试点清单",
    }
