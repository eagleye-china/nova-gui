"""条件表解析与可判定性扫描（法源 §2.1 / §2.2）。

fail-closed：任何未知键、主观词、权重不归一都产出阻断级 issue。
运行时只认受限 JSON 字典（UTF-8），YAML 仅作文档示意。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .contract import (
    CONDITION_FIELDS,
    TABLE_FIELDS,
    Condition,
    ConditionTable,
    FallbackLevel,
    Tier,
)
from .errors import SchemaError

__all__ = [
    "SUBJECTIVE_WORDS",
    "ValidationReport",
    "parse_table",
    "validate_table",
]

# 法源 §2.2：主观词表（命中即不可判定）
SUBJECTIVE_WORDS: tuple[str, ...] = (
    "美观",
    "大气",
    "清爽",
    "醒目",
    "较快",
    "适当",
    "一般",
    "尽量",
    "合理",
    "好看",
)

_WEIGHT_TOL = 1e-9


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """校验报告；``issues`` 非空即阻断。"""

    issues: tuple[str, ...]
    decidable_rate: float
    total: int

    @property
    def ok(self) -> bool:
        return not self.issues

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "issues": list(self.issues),
            "decidable_rate": self.decidable_rate,
            "total": self.total,
        }


def parse_table(payload: dict[str, Any]) -> ConditionTable:
    """把受限 JSON 字典解析为条件表；未知键直接拒绝。"""
    if not isinstance(payload, dict):
        raise SchemaError("条件表顶层必须是 JSON 对象")
    extra = set(payload) - TABLE_FIELDS
    if extra:
        raise SchemaError(f"条件表含未知顶层键：{sorted(extra)}")
    missing = TABLE_FIELDS - set(payload)
    if missing:
        raise SchemaError(f"条件表缺字段：{sorted(missing)}")
    raw_conditions = payload["conditions"]
    if not isinstance(raw_conditions, list) or not raw_conditions:
        raise SchemaError("conditions 必须是非空数组")
    conditions: list[Condition] = []
    for raw in raw_conditions:
        if not isinstance(raw, dict):
            raise SchemaError("单条条件必须是 JSON 对象")
        unknown = set(raw) - CONDITION_FIELDS
        if unknown:
            raise SchemaError(f"条件含未知键：{sorted(unknown)}")
        absent = CONDITION_FIELDS - set(raw)
        # layout_role / layout_visible 是可选字段，不列入必需集合。
        required_absent = {k for k in absent if k not in ("layout_role", "layout_visible")}
        if required_absent:
            raise SchemaError(f"条件缺字段：{sorted(required_absent)}")
        # JSON 里枚举是字符串；解析层负责提升为枚举，构造函数仍拒绝裸字符串。
        normalized = dict(raw)
        try:
            normalized["tier"] = Tier(normalized["tier"])
            normalized["fallback"] = FallbackLevel(normalized["fallback"])
        except ValueError as exc:
            raise SchemaError(f"{raw.get('id')!r}: 非法 tier/fallback：{exc}") from exc
        conditions.append(Condition(**normalized))
    return ConditionTable(
        version=payload["version"],
        domain=payload["domain"],
        conditions=tuple(conditions),
    )


def validate_table(table: ConditionTable) -> ValidationReport:
    """Schema 之上的语义扫描：主观词、权重归一、重复描述。"""
    issues: list[str] = []
    total = len(table.conditions)
    if total == 0:
        issues.append("条件表没有任何条件")

    total_weight = sum(c.weight for c in table.conditions)
    if abs(total_weight - 1.0) > _WEIGHT_TOL:
        issues.append(f"权重合计必须 = 1.0（实测 {total_weight:.9f}）")

    seen_desc: dict[str, str] = {}
    undecidable = 0
    for condition in table.conditions:
        hit = [w for w in SUBJECTIVE_WORDS if w in condition.desc]
        if hit:
            undecidable += 1
            issues.append(f"{condition.id}: desc 含主观词 {hit}")
        if not condition.source.strip():
            undecidable += 1
            issues.append(f"{condition.id}: 无数据源")
        if condition.id in seen_desc and seen_desc[condition.id] != condition.tier.value:
            issues.append(f"{condition.id}: 同一 ID 绑定不同 tier")
        seen_desc[condition.id] = condition.tier.value

    rate = 0.0 if total == 0 else (total - undecidable) / total
    return ValidationReport(issues=tuple(issues), decidable_rate=rate, total=total)
