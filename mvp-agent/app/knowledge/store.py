# SPDX-License-Identifier: MIT
"""只读知识库：SQLite facts + evidence。系统运行期无任何写入接口。"""
import copy
import sqlite3
from app.core.config import get, ROOT


def db_path():
    p = ROOT / get("knowledge", "db_path", "data/knowledge.db")
    return p


def connect_ro():
    """以只读模式打开知识库，杜绝运行期写入。"""
    p = db_path()
    if not p.exists():
        raise RuntimeError("知识库未初始化，请先运行 scripts/init_knowledge.py")
    uri = f"file:{p.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_fact(entity_id):
    """按实体编号精确查询事实，返回深拷贝；未命中返回 None，不猜近似。"""
    conn = connect_ro()
    try:
        row = conn.execute("SELECT * FROM facts WHERE id=?", (entity_id,)).fetchone()
        if row is None:
            return None
        import json
        return {
            "id": row["id"],
            "type": row["type"],
            "attrs": json.loads(row["attrs"]),
            "source": row["source"],
        }
    finally:
        conn.close()


def list_all():
    """列出全部只读事实、证据、关联，供角色知识图谱投影使用。"""
    import json
    conn = connect_ro()
    try:
        facts = [{
            "id": r["id"], "type": r["type"],
            "attrs": json.loads(r["attrs"]), "source": r["source"],
        } for r in conn.execute("SELECT * FROM facts ORDER BY id")]
        evidence = [{"source": r["source"], "snippet": r["snippet"]}
                    for r in conn.execute("SELECT * FROM evidence ORDER BY source")]
        links = [{"link_key": r["link_key"], "document": r["document"]}
                 for r in conn.execute("SELECT * FROM links ORDER BY link_key, document")]
    finally:
        conn.close()
    return {"facts": facts, "evidence": evidence, "links": links}


def resolve_links(link_key):
    """关联编号精确解析。缺失或模糊一律 found=False，绝不拼接猜测。"""
    if not link_key:
        return {"found": False, "documents": [], "reason": "关联编号缺失"}
    conn = connect_ro()
    try:
        rows = conn.execute(
            "SELECT document FROM links WHERE link_key=?", (link_key,)
        ).fetchall()
    finally:
        conn.close()
    docs = [r["document"] for r in rows]
    if not docs:
        return {"found": False, "documents": [], "reason": "关联编号在图谱中无匹配"}
    return {"found": True, "documents": docs, "reason": "关联编号命中"}


def search(query, limit=5):
    """证据检索：按关键词在 evidence 表做简单匹配，返回带来源的片段。"""
    if not query:
        return []
    conn = connect_ro()
    try:
        rows = conn.execute(
            "SELECT source, snippet FROM evidence WHERE snippet LIKE ? LIMIT ?",
            (f"%{query}%", limit),
        ).fetchall()
    finally:
        conn.close()
    return [{"source": r["source"], "snippet": r["snippet"]} for r in rows]


def stats():
    conn = connect_ro()
    try:
        f = conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        e = conn.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
        l = conn.execute("SELECT COUNT(*) FROM links").fetchone()[0]
    finally:
        conn.close()
    return {"facts": f, "evidence": e, "links": l}


def evidence_notice():
    return get("knowledge", "evidence_notice", "")
