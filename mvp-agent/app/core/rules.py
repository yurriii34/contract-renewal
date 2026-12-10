# SPDX-License-Identifier: MIT
"""确定性规则：版本一致性、变更状态、关联编号。不调用模型。"""
ALLOWED_STATUS = {"已确认", "未确认", "未识别", "缺失"}


def compare_versions(contract_version, handover_version, rule_version):
    """比较续签单/交接单/规则基准版本三者是否一致。

    任一缺失或不一致即判 False，绝不交给模型裁决。
    """
    versions = {
        "contract_version": contract_version,
        "handover_version": handover_version,
        "rule_version": rule_version,
    }
    missing = [k for k, v in versions.items() if not v]
    vals = [v for v in versions.values() if v]
    inconsistent = list(versions.keys()) if vals and len(set(vals)) > 1 else []
    consistent = not missing and not inconsistent
    reason = ("三个版本一致" if consistent else
              "版本缺失：" + ",".join(missing) if missing else "版本不一致")
    return {"consistent": consistent, "fields": missing + inconsistent, "reason": reason}


def has_unconfirmed(changes):
    """变更项中是否存在未确认/非法状态。非法状态按未确认处理（fail-closed）。"""
    for c in changes or []:
        st = c.get("status")
        if st not in ALLOWED_STATUS or st != "已确认":
            return True
    return False


def extract_version(text, label):
    """从单据文本解析「标签：值」版本号，找不到返回 None，不猜。"""
    if not text:
        return None
    for line in text.splitlines():
        if label in line and ("：" in line or ":" in line):
            sep = "：" if "：" in line else ":"
            return line.split(sep, 1)[1].strip()
    return None
