"""CDD 核心语义测试（法源 V2.0 §2–§4）。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from nova_gui.cdd import (
    Condition,
    ConditionTable,
    FallbackLevel,
    Instance,
    Tier,
    compute_score,
    detect_conflicts,
    drill_fallback,
    parse_table,
    solve,
    validate_table,
)
from nova_gui.cdd.errors import ConstraintConflict, SchemaError

ROOT = Path(__file__).resolve().parent.parent
TABLE_PATH = ROOT / "examples" / "cdd" / "order_table.json"


@pytest.fixture()
def order_table() -> ConditionTable:
    return parse_table(json.loads(TABLE_PATH.read_text(encoding="utf-8")))


@pytest.fixture()
def paid_instance() -> Instance:
    return Instance(
        instance_id="I-0001",
        values={
            "order.status": "paid",
            "help.available": True,
            "user.role": "edit",
            "order.total": 150000,
            "viewport.width": 1024,
            "locale": "zh-CN",
        },
        context="any",
        dims={"data": "normal", "viewport": "md", "permission": "edit"},
    )


def test_example_table_passes_schema(order_table: ConditionTable) -> None:
    report = validate_table(order_table)
    assert report.ok, report.issues
    assert report.total == 7
    assert report.decidable_rate == 1.0
    assert abs(sum(c.weight for c in order_table.conditions) - 1.0) < 1e-9


def test_schema_rejects_unknown_key() -> None:
    payload = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    payload["conditions"][0]["secret_backdoor"] = True
    with pytest.raises(SchemaError, match="未知键"):
        parse_table(payload)


def test_schema_rejects_weight_drift() -> None:
    payload = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    payload["conditions"][0]["weight"] = 0.3
    report = validate_table(parse_table(payload))
    assert not report.ok
    assert any("权重合计" in issue for issue in report.issues)


def test_schema_rejects_subjective_words() -> None:
    payload = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    payload["conditions"][0]["desc"] = "界面要美观大方"
    report = validate_table(parse_table(payload))
    assert not report.ok
    assert any("主观词" in issue for issue in report.issues)


def test_solve_is_bytewise_deterministic(
    order_table: ConditionTable, paid_instance: Instance
) -> None:
    a = solve(order_table, paid_instance, component_version="1.0.0")
    b = solve(order_table, paid_instance, component_version="1.0.0")
    assert a.canonical_json() == b.canonical_json()
    assert "C-ORDER-001" in a.hits
    assert "C-HELP" in a.hits


def test_context_mismatch_is_not_hit(order_table: ConditionTable, paid_instance: Instance) -> None:
    payload = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    for raw in payload["conditions"]:
        raw["context"] = "permission=readonly"
    table = parse_table(payload)
    result = solve(table, paid_instance)
    assert result.hits == ()
    assert result.misses == ()


def test_conflict_is_reported_and_blocks_solving(
    paid_instance: Instance,
) -> None:
    conditions = [
        Condition(
            id="C-EXIT",
            desc="必须提供退出",
            tier=Tier.M1,
            subject="order.status",
            operator="exists",
            threshold="",
            context="any",
            weight=0.5,
            source="db.orders.status",
            fallback=FallbackLevel.L4,
            owner="产品",
            version="1.0.0",
            layout_role="action_bar",
            layout_visible=True,
        ),
        Condition(
            id="C-HELP",
            desc="必须隐藏操作条",
            tier=Tier.M1,
            subject="help.available",
            operator="exists",
            threshold="",
            context="any",
            weight=0.5,
            source="svc.help",
            fallback=FallbackLevel.L4,
            owner="产品",
            version="1.0.0",
            layout_role="action_bar",
            layout_visible=False,
        ),
    ]
    table = ConditionTable("1.0.0", "order", tuple(conditions))
    assert detect_conflicts(table)
    with pytest.raises(ConstraintConflict):
        solve(table, paid_instance)


def test_four_level_drill_covers_all_levels(
    order_table: ConditionTable, paid_instance: Instance
) -> None:
    records = drill_fallback(order_table, paid_instance)
    assert [r.actual_level.value for r in records] == ["L1", "L2", "L3", "L4"]
    assert all(r.expected_level is r.actual_level for r in records)
    assert all(r.snapshot for r in records)


def test_l4_defers_non_survival_m2(order_table: ConditionTable, paid_instance: Instance) -> None:
    result = solve(order_table, paid_instance, solver_error=True)
    assert result.fallback_level is FallbackLevel.L4
    assert "C-ORDER-002" in result.deferred
    assert "C-ORDER-003" in result.deferred


def test_score_formula_matches_law() -> None:
    """法源 §4.3：B=0.86, P=0.15, S=0.71。"""
    conditions = [
        Condition(
            id="C-EXIT",
            desc="必须提供退出",
            tier=Tier.M1,
            subject="order.status",
            operator="exists",
            threshold="",
            context="any",
            weight=0.14,
            source="db.orders.status",
            fallback=FallbackLevel.L4,
            owner="产品",
            version="1.0.0",
        ),
        Condition(
            id="C-ORDER-001",
            desc="金额达到阈值显示风控",
            tier=Tier.M1,
            subject="order.total",
            operator="gte",
            threshold=100000,
            context="any",
            weight=0.86,
            source="db.orders.total",
            fallback=FallbackLevel.L3,
            owner="产品",
            version="1.0.0",
        ),
    ]
    table = ConditionTable("1.0.0", "order", tuple(conditions))
    instance = Instance("I-X", {"order.status": None, "order.total": 200000})
    result = solve(table, instance)
    verdict = compute_score(
        table, result, instance, conflict_count=2, illegal_writes=1, pending_items=3
    )
    assert verdict.base == pytest.approx(0.86)
    assert verdict.deduction == pytest.approx(0.15)
    assert verdict.score == pytest.approx(0.71)
    assert verdict.qualified is False  # M1 未全命中，前置否决


def test_concession_zero_denominator_is_zero() -> None:
    """修正 C4：没有 optional 条件时让步量必须是 0.0，不得 0/0。"""
    condition = Condition(
        id="C-EXIT",
        desc="必须提供退出",
        tier=Tier.M1,
        subject="order.status",
        operator="exists",
        threshold="",
        context="any",
        weight=1.0,
        source="db.orders.status",
        fallback=FallbackLevel.L4,
        owner="产品",
        version="1.0.0",
    )
    table = ConditionTable("1.0.0", "order", (condition,))
    instance = Instance("I-Y", {"order.status": "paid"})
    verdict = compute_score(table, solve(table, instance), instance)
    assert verdict.concession == 0.0
    assert verdict.qualified is True
