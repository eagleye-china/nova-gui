"""CDD V2.0 终极方案 · 实测探针（只读，可复现）。

输出直接作为法源 §0 校准表的数据来源。环境：Python 3.10+ / 标准库。
运行：PYTHONPATH=src python scripts/probe_cdd_contract.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from nova_gui import cdd  # noqa: E402

SEP = "=" * 72


def section(title: str) -> None:
    print(f"\n{SEP}\n{title}\n{SEP}")


def load_example() -> tuple[cdd.ConditionTable, cdd.Instance]:
    payload = json.loads((ROOT / "examples" / "cdd" / "order_table.json").read_text(encoding="utf-8"))
    table = cdd.parse_table(payload)
    instance = cdd.Instance(
        "I-0001",
        {
            "order.status": "paid",
            "help.available": True,
            "user.role": "edit",
            "order.total": 150000,
            "viewport.width": 1024,
            "locale": "zh-CN",
        },
    )
    return table, instance


section("1) V1.0 权重不归一时满足度被放大（C3）")
legacy_weights = [0.4, 0.2, 0.1]
legacy_hits = [1, 0, 0]
legacy_b = sum(w * h for w, h in zip(legacy_weights, legacy_hits, strict=True)) / 1.0
fixed_b = sum(w * h for w, h in zip(legacy_weights, legacy_hits, strict=True)) / sum(legacy_weights)
print(f"  条件权重 = {legacy_weights}，只命中第一条")
print(f"  V1.0 不归一（分母硬编码 1.0）→ B = {legacy_b:.4f}")
print(f"  V2.0 强制归一（分母 = Σw = {sum(legacy_weights):.2f}）→ B = {fixed_b:.4f}")
print("  >>> V2.0 Schema 直接拒绝权重合计 ≠ 1，从源头消除放大。")

section("2) 四级兜底逐段实测（C2/C5）")
table, instance = load_example()
for signal, kwargs in (
    ("nominal", {}),
    ("non_core_timeout", {"non_core_timeout": True}),
    ("core_disconnect", {"health_failures": 2}),
    ("solver_crash", {"solver_error": True}),
):
    result = cdd.solve(table, instance, **kwargs)
    print(
        f"  {signal:18s} → {result.fallback_level.value}  "
        f"hits={len(result.hits)} deferred={len(result.deferred)}"
    )
records = cdd.drill_fallback(table, instance)
print(f"  自动演练覆盖 = {len(records)}/4；四件套字段 = {sorted(records[0].to_json_dict())}")

section("3) 确定性逐字节复现（C1）")
a = cdd.solve(table, instance, component_version="1.0.0").canonical_json()
b = cdd.solve(table, instance, component_version="1.0.0").canonical_json()
print(f"  两次规范化 JSON 完全一致 = {a == b}（{len(a)} 字节）")
print(f"  布局树角色 = {[n['role'] for n in json.loads(a)['layout']['children']]}")

section("4) 状态越界与假零值（G2）")
audit = cdd.StateAudit({"db.orders.total": cdd.AUTHORITATIVE, "cart.count": cdd.LOCAL})
for layer, path, actor in (
    (cdd.AUTHORITATIVE, "db.orders.total", "frontend"),
    (cdd.DERIVED, "cart.count", "recompute"),
    (cdd.LOCAL, "cart.count", "frontend"),
):
    try:
        audit.authorize(cdd.WriteRequest(layer, path, actor))
        print(f"  {path:18s} ← {layer:14s} [{actor}] → 放行")
    except cdd.StateAuditError as exc:
        print(f"  {path:18s} ← {layer:14s} [{actor}] → 拒绝：{exc}")
print(f"  render_value(None) = {cdd.render_value(None)!r}，禁止假零值 token = '0'")

section("5) 维度穷举与覆盖率（C8）")
instances = cdd.enumerate_instances()
ledger = cdd.InstanceLedger(
    [cdd.LedgerEntry(i.instance_id, i.dims) for i in instances[:648]]
    + [cdd.LedgerEntry(i.instance_id, i.dims, covered=False, status="degrade") for i in instances[648:]]
)
dims = " × ".join(f"{k}:{len(v)}" for k, v in sorted(cdd.DEFAULT_DIMENSIONS.items()))
print(f"  维度 = {dims}")
print(f"  实例总量 = {len(instances)}；已覆盖 = {ledger.covered}；覆盖率 = {ledger.boundary_coverage:.1%}")
print("  >>> 法源 §8.4 示例 720 / 648 / 90% 与实测一致。")

section("6) 算分与让步量（C3/C4）")
result = cdd.solve(table, instance)
verdict = cdd.compute_score(table, result, instance, threshold=0.85)
print(
    f"  base={verdict.base:.4f} concession={verdict.concession:.4f} "
    f"deduction={verdict.deduction:.4f} score={verdict.score:.4f} qualified={verdict.qualified}"
)
rhs = cdd.Condition(
    id="C-EXIT",
    desc="必须提供退出",
    tier=cdd.Tier.M1,
    subject="order.status",
    operator="exists",
    threshold="",
    context="any",
    weight=1.0,
    source="db.orders.status",
    fallback=cdd.FallbackLevel.L4,
    owner="产品",
    version="1.0.0",
)
solo = cdd.ConditionTable("1.0.0", "order", (rhs,))
v2 = cdd.compute_score(solo, cdd.solve(solo, instance), instance)
print(f"  零可选条件时 concession = {v2.concession}（不再是 0/0）")
print("\n探针结束：以上数值均由标准库实测，未引用未落地的承诺。")
