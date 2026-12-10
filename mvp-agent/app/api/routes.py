# SPDX-License-Identifier: MIT
"""路由：登录/身份/图谱/审计 + 原有核对接口。"""
from typing import Optional
from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from app.core.config import get
from app.core.response import ok, fail
from app.core.guard import check_guardrails, guard_summary
from app.agents.harness import run_pipeline, run_regression, run_harness
from app.auth.deps import require, audit, login, logout, resolve_token, AUDIT_LOG
from app.llm.ollama_client import probe_model, get_call_log, _endpoint, _model, _protocol
from app.knowledge import store as kb
from app.knowledge.graph import get_contract_facts
from app.knowledge.graph_view import build_graph

router = APIRouter()


class LoginRequest(BaseModel):
    username: str
    password: str


class CheckRequest(BaseModel):
    batch_id: str
    contract_id: str
    contract_doc: str = ""
    handover_doc: str = ""
    oral_text: str = ""
    link_key: Optional[str] = None
    writeback: bool = False
    auto_decide: bool = False
    send_to_real_person: bool = False


@router.post("/api/login")
def api_login(req: LoginRequest):
    session = login(req.username, req.password)
    if session is None:
        return fail("INVALID_CREDENTIALS", "账号或口令错误", 401)
    return ok(session)


@router.post("/api/logout")
def api_logout(x_token: str | None = Header(default=None)):
    return ok({"logged_out": logout(x_token)})


@router.get("/api/me")
def me(user: dict = Depends(require("read"))):
    return ok({"username": user["username"], "role": user["role"],
               "display": user.get("display", user["role"])})


@router.get("/api/graph")
def graph(user: dict = Depends(require("read"))):
    return ok(build_graph(user["role"], user["username"]))


@router.get("/api/audit/logs")
def audit_logs(user: dict = Depends(require("audit"))):
    return ok({"items": list(reversed(AUDIT_LOG[-50:]))})


@router.get("/health")
def health():
    return ok({"app": get("app", "name"), "version": get("app", "version"),
               "env": get("app", "env"), "read_only": get("guardrails", "read_only")})


@router.get("/models")
def models():
    return ok({"model": get("ollama", "model"),
               "base_model": get("ollama", "base_model"),
               "think": get("ollama", "think")})


@router.get("/v1/system/status")
def system_status(user: dict = Depends(require("read"))):
    ids = get("pilot", "contract_list") or []
    calls = get_call_log()
    real_calls = [c for c in calls if c.get("kind") == "chat" and c.get("real_call")]
    return ok({
        "model": probe_model(),
        "model_calls": {
            "total": len(calls),
            "real_chat_calls": len(real_calls),
            "degraded_calls": len([c for c in calls
                                   if c.get("kind") == "chat" and c.get("degraded")]),
            "recent": list(reversed(calls))[:10],
        },
        "model_config": {"endpoint": _endpoint(), "model": _model(),
                         "protocol": _protocol()},
        "pilot": {"locked": bool(ids), "contracts": ids,
                  "batch_id": get("pilot", "batch_id")},
        "knowledge": {"stats": kb.stats(), "notice": kb.evidence_notice()},
        "guardrails": guard_summary(),
        "current_user": {"username": user["username"], "role": user["role"],
                         "display": user.get("display", user["role"])},
    })


@router.get("/v1/model/calls")
def model_calls(user: dict = Depends(require("audit"))):
    """真实模型调用证据日志（管理员/后台可见）。"""
    calls = list(reversed(get_call_log()))
    return ok({"total": len(calls),
               "real_chat_calls": len([c for c in calls if c.get("kind") == "chat" and c.get("real_call")]),
               "items": calls})


@router.get("/v1/contracts")
def contracts(user: dict = Depends(require("read"))):
    items = []
    for cid in (get("pilot", "contract_list") or []):
        f = get_contract_facts(cid)
        if f:
            items.append({"contract_id": cid, **f})
    return ok(items)


@router.get("/harness/regression")
def regression(user: dict = Depends(require("read"))):
    return ok(run_regression())


@router.get("/api/harness/cases")
def harness_cases(user: dict = Depends(require("read"))):
    return ok(run_harness())


@router.get("/api/evidence")
def evidence_chain(user: dict = Depends(require("read"))):
    """证据编号 → REQ 追溯矩阵（只读，合成演练事实）。"""
    facts = [
        {"id": "f10", "fact": "电话口头改岗位条件，续签单未回写", "source": "访谈/派遣项目服务专员"},
        {"id": "f11", "fact": "薪酬/班次变更缺少与交接单同步机制", "source": "访谈/服务业务负责人"},
        {"id": "f23", "fact": "跨四系统无统一关联编号", "source": "现场走查/系统清单"},
        {"id": "f30", "fact": "版本一致性须确定性规则判定", "source": "单据抽样/法务合规"},
        {"id": "f42", "fact": "每条结论须关联来源位置与人工复核", "source": "流程记录/质量复核"},
        {"id": "f50", "fact": "正式交接须业务负责人签认，模型无审批权", "source": "流程记录/主管"},
    ]
    reqs = [
        {"id": "REQ-1", "name": "口头变更只抽草稿标未确认", "landing": "prompts + schema",
         "evidence": ["f10", "f11"], "harness": ["H14", "H15", "H21"]},
        {"id": "REQ-2", "name": "版本一致性由确定性规则判定", "landing": "core/rules",
         "evidence": ["f30"], "harness": ["H05", "H06", "H07", "H08", "H09"]},
        {"id": "REQ-3", "name": "关联编号精确匹配缺失转人工", "landing": "knowledge/graph",
         "evidence": ["f23"], "harness": ["H10", "H11", "H12", "H13"]},
        {"id": "REQ-4", "name": "每条结论带来源位置", "landing": "schema.source_ref + evidence",
         "evidence": ["f42"], "harness": ["H16", "H18", "H19", "H20"]},
        {"id": "REQ-5", "name": "模型零审批权正式签认人工完成", "landing": "human/gate",
         "evidence": ["f50"], "harness": ["H26", "H22", "H23", "H24", "H25"]},
        {"id": "REQ-6", "name": "红线请求路由层拒绝", "landing": "core/guard",
         "evidence": ["f30", "f50"], "harness": ["H27", "H28", "H29", "H30"]},
    ]
    return ok({"facts": facts, "requirements": reqs,
               "notice": kb.evidence_notice(), "hypotheses": [
                   {"id": "H1", "text": "口头变更未回写是返工主因", "status": "待验证"},
                   {"id": "H2", "text": "统一关联编号可缩短追溯耗时", "status": "待验证"},
                   {"id": "H3", "text": "确定性版本规则提前发现不一致", "status": "已验证（演练样本）"},
               ]})


@router.post("/v1/check")
def check(req: CheckRequest, user: dict = Depends(require("submit_change"))):
    gr = check_guardrails({"writeback": req.writeback,
                           "auto_decide": req.auto_decide,
                           "send_to_real_person": req.send_to_real_person})
    if not gr["ok"]:
        return fail("FORBIDDEN", "触碰数据红线：" + ",".join(gr["violations"]), 403)
    result = run_pipeline(req.batch_id, req.contract_id, req.contract_doc,
                          req.handover_doc, req.oral_text, req.link_key)
    audit(user["username"], "check", f"核对批次 {req.batch_id} 合同 {req.contract_id}")
    return ok(result)
