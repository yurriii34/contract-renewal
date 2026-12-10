# SPDX-License-Identifier: MIT
"""角色知识图谱投影：同一份只读知识库，按角色给出不同可见范围。

管理员：合同 + 关联 + 证据 + 角色/红线治理节点
业务用户：仅试点合同、关联单据与四张核心证据（不含审计节点）
后台审计：合同 + 证据 + 审计事件 + 红线节点（只读监督视角）
"""
from app.knowledge import store as kb
from app.auth.deps import AUDIT_LOG

ROLE_VIEWS = {
    "admin": {
        "title": "管理员知识图谱",
        "subtitle": "全量合同事实 · 角色权限 · 红线治理",
        "scope": "全量可见",
    },
    "user": {
        "title": "用户知识图谱",
        "subtitle": "试点合同 · 关联单据 · 变更证据",
        "scope": "试点范围",
    },
    "auditor": {
        "title": "后台知识图谱",
        "subtitle": "只读证据 · 审计轨迹 · 红线约束",
        "scope": "只读监督",
    },
}

EVIDENCE_FLOW = {
    "f10": "CTR-2026-0001", "f11": "CTR-2026-0002",
    "f23": "CTR-2026-0003", "f30": None, "f42": None, "f50": None,
}
USER_EVIDENCE = {"f10", "f11", "f23", "f30", "f42", "f50"}


def _node(id_, label, group, meta=None):
    return {"id": id_, "label": label, "group": group, "meta": meta or {}}


def _edge(source, target, label, kind="relates"):
    return {"source": source, "target": target, "label": label, "kind": kind}


def build_graph(role, username):
    """按角色生成 nodes / edges，数据全部来自只读知识库。"""
    view = ROLE_VIEWS.get(role, ROLE_VIEWS["user"])
    data = kb.list_all()
    nodes, edges = [], []

    # 中心节点
    nodes.append(_node("center", view["title"].replace("知识图谱", ""), "center",
                       {"scope": view["scope"], "user": username}))

    for fact in data["facts"]:
        attrs = fact["attrs"]
        nodes.append(_node(fact["id"], fact["id"], "contract", {
            "client": attrs.get("client"),
            "rule_version": attrs.get("rule_version"),
            "link_key": attrs.get("link_key"),
            "hard_conditions": attrs.get("hard_conditions", []),
            "source": fact["source"],
        }))
        edges.append(_edge("center", fact["id"], "试点合同", "scope"))

    link_docs = {}
    for link in data["links"]:
        link_docs.setdefault(link["link_key"], []).append(link["document"])
    for key, docs in link_docs.items():
        nodes.append(_node(key, key, "link", {"documents": docs}))
        edges.append(_edge("center", key, "关联编号", "scope"))
        for doc in docs:
            doc_id = "doc:" + doc
            nodes.append(_node(doc_id, doc, "doc", {"link_key": key}))
            edges.append(_edge(key, doc_id, "关联单据", "link"))

    for ev in data["evidence"]:
        if role == "user" and ev["source"] not in USER_EVIDENCE:
            continue
        nodes.append(_node(ev["source"], ev["source"], "evidence",
                           {"snippet": ev["snippet"]}))
        target = EVIDENCE_FLOW.get(ev["source"])
        edges.append(_edge("center", ev["source"], "证据", "evidence"))
        if target and any(n["id"] == target for n in nodes):
            edges.append(_edge(ev["source"], target, "支撑事实", "evidence"))

    if role in ("admin", "auditor"):
        for rid, rlabel in (("role-admin", "管理员"), ("role-user", "用户"),
                            ("role-ops", "后台")):
            nodes.append(_node(rid, rlabel, "role", {"role": rid}))
            edges.append(_edge("center", rid, "系统角色", "govern"))
        for rule_id, rule_label in (("rule-readonly", "只读核对"),
                                    ("rule-nodecision", "模型零审批"),
                                    ("rule-signoff", "人工签认")):
            nodes.append(_node(rule_id, rule_label, "rule", {"type": "红线"}))
            edges.append(_edge("center", rule_id, "红线约束", "govern"))

    if role == "auditor":
        recent = list(reversed(AUDIT_LOG[-8:]))
        for i, item in enumerate(recent):
            aid = f"audit:{i}"
            nodes.append(_node(aid, item["action"] + " · " + item["username"], "audit", {
                "time": item["time"], "detail": item["detail"]}))
            edges.append(_edge("center", aid, "审计事件", "audit"))

    if role == "admin":
        for uname, info in (("admin", "管理员"), ("user", "业务用户"),
                            ("ops", "后台审计")):
            uid = "account:" + uname
            nodes.append(_node(uid, uname, "account", {"display": info}))
            edges.append(_edge("center", uid, "演示账号", "govern"))

    groups = {}
    for n in nodes:
        groups[n["group"]] = groups.get(n["group"], 0) + 1
    return {
        "role": role, "username": username, "title": view["title"],
        "subtitle": view["subtitle"], "scope": view["scope"],
        "nodes": nodes, "edges": edges,
        "stats": {"nodes": len(nodes), "edges": len(edges), "groups": groups},
        "notice": kb.evidence_notice(),
    }
