"""CDD（Constraint-Driven Development）零依赖内核。

法源：`docs/生成式UI-企业级旗舰版落地实施方案.md` V2.0。
四层范式中的 L2 约束层；不 import NDD / IDD / PySide6，可在纯 Python CI 运行。
"""
from __future__ import annotations

from ..__about__ import __version__
from .audit import AUTHORITATIVE, DERIVED, LAYERS, LOCAL, StateAudit, WriteRequest, render_value
from .contract import (
    CONDITION_FIELDS,
    M2_SURVIVAL,
    OPERATORS,
    TABLE_FIELDS,
    TIERS,
    Condition,
    ConditionTable,
    FallbackLevel,
    Instance,
    LayoutNode,
    Tier,
)
from .errors import (
    CDDError,
    ConstraintConflict,
    SchemaError,
    StateAuditError,
    UndecidableError,
)
from .ledger import DEFAULT_DIMENSIONS, InstanceLedger, LedgerEntry, enumerate_instances
from .score import Verdict, compute_score
from .solver import DrillRecord, SolveRequest, SolveResult, detect_conflicts, drill_fallback, solve
from .validate import SUBJECTIVE_WORDS, ValidationReport, parse_table, validate_table

__all__ = [
    "AUTHORITATIVE",
    "CONDITION_FIELDS",
    "DEFAULT_DIMENSIONS",
    "DERIVED",
    "LAYERS",
    "LOCAL",
    "M2_SURVIVAL",
    "OPERATORS",
    "SUBJECTIVE_WORDS",
    "TABLE_FIELDS",
    "TIERS",
    "CDDError",
    "Condition",
    "ConditionTable",
    "ConstraintConflict",
    "DrillRecord",
    "FallbackLevel",
    "Instance",
    "InstanceLedger",
    "LayoutNode",
    "LedgerEntry",
    "SchemaError",
    "SolveRequest",
    "SolveResult",
    "StateAudit",
    "StateAuditError",
    "Tier",
    "UndecidableError",
    "ValidationReport",
    "Verdict",
    "WriteRequest",
    "__version__",
    "compute_score",
    "detect_conflicts",
    "drill_fallback",
    "enumerate_instances",
    "parse_table",
    "render_value",
    "solve",
    "validate_table",
]
