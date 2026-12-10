"""确定性求解器与四级兜底（法源 §3 / §4.4）。

不依赖随机数、系统时间或字典遍历顺序；相同输入产出逐字节相同的布局树。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .contract import (
    M2_SURVIVAL,
    Condition,
    ConditionTable,
    FallbackLevel,
    Instance,
    LayoutNode,
    Tier,
)
from .errors import CDDError, ConstraintConflict, SchemaError

__all__ = [
    "DrillRecord",
    "SolveRequest",
    "SolveResult",
    "detect_conflicts",
    "drill_fallback",
    "solve",
]

_TIER_ORDER = {Tier.M1: 0, Tier.M2: 1, Tier.M3: 2, Tier.OPTIONAL: 3}


@dataclass(frozen=True, slots=True)
class SolveRequest:
    """可复现三元组：条件版本 + 实例 + 组件库版本。"""

    table_version: str
    instance: Instance
    component_version: str

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "table_version": self.table_version,
            "instance": self.instance.to_json_dict(),
            "component_version": self.component_version,
        }


@dataclass(frozen=True, slots=True)
class SolveResult:
    """求解结果；``to_json_dict`` 输出规范化快照。"""

    layout: LayoutNode
    hits: tuple[str, ...]
    misses: tuple[str, ...]
    deferred: tuple[str, ...]
    fallback_level: FallbackLevel
    signals: tuple[str, ...] = field(default_factory=tuple)

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "layout": self.layout.to_json_dict(),
            "hits": list(self.hits),
            "misses": list(self.misses),
            "deferred": list(self.deferred),
            "fallback_level": self.fallback_level.value,
            "signals": list(self.signals),
        }

    def canonical_json(self) -> str:
        return json.dumps(self.to_json_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class DrillRecord:
    """四级兜底四件套：触发信号 → 实际级别 → 文本快照 → 台账记录。"""

    signal: str
    expected_level: FallbackLevel
    actual_level: FallbackLevel
    snapshot: str
    ledger_entry: dict[str, Any]

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "signal": self.signal,
            "expected_level": self.expected_level.value,
            "actual_level": self.actual_level.value,
            "snapshot": self.snapshot,
            "ledger_entry": dict(self.ledger_entry),
        }


def detect_conflicts(table: ConditionTable) -> tuple[str, ...]:
    """M1 条件中相同 layout_role 声明互斥可见性 → 冲突（法源 §3.2）。"""
    by_role: dict[str, list[Condition]] = {}
    for condition in table.conditions:
        if condition.tier is Tier.M1 and condition.layout_role:
            by_role.setdefault(condition.layout_role, []).append(condition)
    conflicts: list[str] = []
    for role, group in sorted(by_role.items()):
        declared = {
            c.layout_visible for c in group if c.layout_visible is not None
        }
        if True in declared and False in declared:
            conflicts.append(f"M1 条件在 layout_role={role!r} 上可见性互斥")
    return tuple(conflicts)


def _ordered(conditions: list[Condition]) -> list[Condition]:
    """稳定排序：tier → 权重降序 → id（法源 §3.1）。"""
    return sorted(conditions, key=lambda c: (_TIER_ORDER[c.tier], -c.weight, c.id))


def _resolve_level(
    *,
    health_failures: int,
    non_core_timeout: bool,
    solver_error: bool,
) -> tuple[FallbackLevel, tuple[str, ...]]:
    if solver_error:
        return FallbackLevel.L4, ("solver_error",)
    if health_failures >= 2:
        return FallbackLevel.L3, ("health_failures>=2",)
    if non_core_timeout:
        return FallbackLevel.L2, ("non_core_timeout",)
    return FallbackLevel.L1, ()


def _is_deferred(condition: Condition, level: FallbackLevel) -> bool:
    """法源 §2.3：L4 只保 M2_SURVIVAL，其余 M2 记为 deferred。"""
    return level is FallbackLevel.L4 and condition.tier is Tier.M2 and condition.id not in M2_SURVIVAL


def solve(
    table: ConditionTable,
    instance: Instance,
    *,
    component_version: str = "1.0.0",
    health_failures: int = 0,
    non_core_timeout: bool = False,
    solver_error: bool = False,
) -> SolveResult:
    """对单个实例求解。必守冲突直接抛 :class:`ConstraintConflict`。"""
    conflicts = detect_conflicts(table)
    if conflicts:
        raise ConstraintConflict("; ".join(conflicts))

    level, signals = _resolve_level(
        health_failures=health_failures,
        non_core_timeout=non_core_timeout,
        solver_error=solver_error,
    )

    hits: list[str] = []
    misses: list[str] = []
    deferred: list[str] = []
    visible_by_role: dict[str, bool] = {}
    for condition in _ordered(list(table.conditions)):
        if not condition.applicable(instance):
            continue
        if _is_deferred(condition, level):
            deferred.append(condition.id)
            continue
        hit = condition.evaluate(instance)
        # L3/L4：M3 一律不参与命中判定，显式占位（法源 §2.3）。
        if level in (FallbackLevel.L3, FallbackLevel.L4) and condition.tier is Tier.M3:
            deferred.append(condition.id)
            continue
        if hit:
            hits.append(condition.id)
        else:
            misses.append(condition.id)
        if condition.layout_role:
            visible = condition.layout_visible if condition.layout_visible is not None else hit
            visible_by_role[condition.layout_role] = visible_by_role.get(
                condition.layout_role, True
            ) and visible

    # L4 时非生存 M2 / M3 已在上面 deferred，visible_by_role 只剩 M1 + M2_SURVIVAL。
    roots = [
        LayoutNode(role=role, visible=visible)
        for role, visible in sorted(visible_by_role.items())
    ]

    layout = LayoutNode(role="root", children=tuple(roots))
    return SolveResult(
        layout=layout,
        hits=tuple(hits),
        misses=tuple(misses),
        deferred=tuple(deferred),
        fallback_level=level,
        signals=signals,
    )


def drill_fallback(table: ConditionTable, instance: Instance) -> tuple[DrillRecord, ...]:
    """四级兜底自动演练（法源 §4.4）；缺级即视为未演练。"""
    scenarios: tuple[tuple[str, FallbackLevel, dict[str, Any]], ...] = (
        ("nominal", FallbackLevel.L1, {}),
        ("non_core_timeout", FallbackLevel.L2, {"non_core_timeout": True}),
        ("core_disconnect", FallbackLevel.L3, {"health_failures": 2}),
        ("solver_crash", FallbackLevel.L4, {"solver_error": True}),
    )
    records: list[DrillRecord] = []
    for signal, expected, kwargs in scenarios:
        try:
            result = solve(table, instance, **kwargs)
        except CDDError as exc:  # pragma: no cover - 演练场景不应触发契约错
            raise SchemaError(f"兜底演练 {expected.value} 异常：{exc}") from exc
        if result.fallback_level is not expected:
            raise SchemaError(
                f"兜底演练级别漂移：{signal} 期望 {expected.value}，实际 {result.fallback_level.value}"
            )
        records.append(
            DrillRecord(
                signal=signal,
                expected_level=expected,
                actual_level=result.fallback_level,
                snapshot=result.canonical_json(),
                ledger_entry={
                    "instance_id": instance.instance_id,
                    "level": expected.value,
                    "hits": list(result.hits),
                    "deferred": list(result.deferred),
                },
            )
        )
    return tuple(records)
