# SPDX-License-Identifier: MIT
"""离线初始化只读知识库：facts / evidence / links 三张表。

本脚本是唯一允许写入知识库的地方；服务运行期只有只读连接。
全部数据为合成演练事实，合同正文与员工 PII 不入库。
"""
import json
import sqlite3
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.core.config import ROOT, get

DB = ROOT / get("knowledge", "db_path", "data/knowledge.db")
DB.parent.mkdir(parents=True, exist_ok=True)

FACTS = [
    ("CTR-2026-0001", "合同", {
        "client": "上海外服集团-零售业态", "position": "门店店员",
        "rule_version": "v3", "link_key": "LK-2001",
        "hard_conditions": ["续签须提前30天发起", "岗位条件变更须法务复核"],
    }, "source/discovery-report.md#f10"),
    ("CTR-2026-0002", "合同", {
        "client": "上海外服集团-制造业", "position": "产线操作工",
        "rule_version": "v2", "link_key": "LK-2002",
        "hard_conditions": ["夜班资格须体检合格", "班次变更须交接单同步"],
    }, "source/discovery-report.md#f11"),
    ("CTR-2026-0003", "合同", {
        "client": "上海外服集团-物流业态", "position": "仓储调度",
        "rule_version": "v4", "link_key": "LK-2003",
        "hard_conditions": ["薪酬结构调整须书面确认", "交接须关联编号"],
    }, "source/discovery-report.md#f23"),
]

EVIDENCE = [
    ("f10", "电话中口头改了岗位条件，续签单未回写，交接单仍引用旧版本"),
    ("f11", "班次/薪酬变更缺少与交接单的同步机制，到岗后才发现返工"),
    ("f23", "跨 HRIS、合同系统、签章平台、文档库没有统一关联编号"),
    ("f30", "版本一致性必须由确定性规则判定，不由模型裁决"),
    ("f42", "每条变更结论须关联来源位置与人工复核记录"),
    ("f50", "正式交接须业务负责人签认，模型无审批权"),
]

LINKS = [
    ("LK-2001", "续签单-CTR-2026-0001"),
    ("LK-2001", "交接单-CTR-2026-0001"),
    ("LK-2002", "续签单-CTR-2026-0002"),
    ("LK-2002", "交接单-CTR-2026-0002"),
    ("LK-2003", "续签单-CTR-2026-0003"),
    ("LK-2003", "交接单-CTR-2026-0003"),
]


def main():
    conn = sqlite3.connect(str(DB))
    conn.execute("DROP TABLE IF EXISTS facts")
    conn.execute("DROP TABLE IF EXISTS evidence")
    conn.execute("DROP TABLE IF EXISTS links")
    conn.execute("CREATE TABLE facts (id TEXT PRIMARY KEY, type TEXT, attrs TEXT, source TEXT)")
    conn.execute("CREATE TABLE evidence (source TEXT, snippet TEXT)")
    conn.execute("CREATE TABLE links (link_key TEXT, document TEXT)")
    conn.executemany("INSERT INTO facts VALUES (?,?,?,?)",
                     [(i, t, json.dumps(a, ensure_ascii=False), s) for i, t, a, s in FACTS])
    conn.executemany("INSERT INTO evidence VALUES (?,?)", EVIDENCE)
    conn.executemany("INSERT INTO links VALUES (?,?)", LINKS)
    conn.commit()
    conn.close()
    print(f"initialized: {DB} | facts={len(FACTS)} evidence={len(EVIDENCE)} links={len(LINKS)}")


if __name__ == "__main__":
    main()
