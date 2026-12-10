"""约束满足度算分（法源 §4.2 / §4.3，修正权重失真与 0/0 让步量）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .contract import M2_SURVIVAL, ConditionTable, FallbackLevel, Instance, Tier
from .solver import SolveResult

__all__ = ["Verdict", "compute_score"]


@dataclass(frozen=True, slots=True)
class Verdict:
    """算分结果；``qualified=False`` 时 score 仍保留便于诊断。"""

    score: float
    base: float
    concession: float
    deduction: float
    qualified: bool
    threshold: float
    prerequisite_ok: bool
    reasons: tuple[str, ...]
    detail: dict[str, Any]

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "score": self.score,
            "base": self.base,
            "concession": self.concession,
            "deduction": self.deduction,
            "qualified": self.qualified,
            "threshold": self.threshold,
            "prerequisite_ok": self.prerequisite_ok,
            "reasons": list(self.reasons),
            "detail": dict(self.detail),
        }


def compute_score(
    table: ConditionTable,
    result: SolveResult,
    instance: Instance,
    *,
    threshold: float = 0.85,
    penalty_cap: float = 1.0,
    conflict_count: int = 0,
    illegal_writes: int = 0,
    pending_items: int = 0,
) -> Verdict:
    """按法源 §4.2 计算满足度；权重分母只含适用条件。"""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("threshold 必须落在 0–1")
    if not 0.0 <= penalty_cap <= 1.0:
        raise ValueError("penalty_cap 必须落在 0–1")

    hits = set(result.hits)
    eligible = [c for c in table.conditions if c.applicable(instance)]
    eligible_weight = sum(c.weight for c in eligible)
    if eligible_weight <= 0.0:
        base = 0.0
    else:
        base = sum(c.weight for c in eligible if c.id in hits) / eligible_weight

    optional = [c for c in eligible if c.tier is Tier.OPTIONAL]
    optional_total = sum(c.weight for c in optional)
    if optional_total <= 0.0:
        # 修正 C4：零可选条件时让步量定义为 0.0，避免 0/0。
        concession = 0.0
    else:
        conceded = sum(c.weight for c in optional if c.id not in hits)
        concession = conceded / optional_total

    deduction = min(
        penalty_cap,
        0.05 * conflict_count + 0.02 * illegal_writes + 0.01 * pending_items,
    )
    score = max(0.0, base - deduction)

    reasons: list[str] = []
    is_l4 = result.fallback_level is FallbackLevel.L4
    for condition in eligible:
        if condition.tier is Tier.M1 and condition.id not in hits:
            reasons.append(f"M1 未满足：{condition.id}（任何级别都不允许）")
        if condition.tier is Tier.M2 and condition.id not in hits:
            if not is_l4:
                reasons.append(f"M2 未满足：{condition.id}（L4 之外必须 100%）")
            elif condition.id in M2_SURVIVAL:
                reasons.append(f"M2 生存条件未满足：{condition.id}（L4 也必须保命）")
    prerequisite_ok = not reasons
    qualified = prerequisite_ok and score >= threshold

    return Verdict(
        score=score,
        base=base,
        concession=concession,
        deduction=deduction,
        qualified=qualified,
        threshold=threshold,
        prerequisite_ok=prerequisite_ok,
        reasons=tuple(reasons),
        detail={
            "conflict_count": conflict_count,
            "illegal_writes": illegal_writes,
            "pending_items": pending_items,
            "optional_total_weight": optional_total,
            "eligible_weight": eligible_weight,
            "fallback_level": result.fallback_level.value,
            "tier_counts": {
                tier.value: sum(1 for c in eligible if c.tier is tier)
                for tier in (Tier.M1, Tier.M2, Tier.M3, Tier.OPTIONAL)
            },
        },
    )
