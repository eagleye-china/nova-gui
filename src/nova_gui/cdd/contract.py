"""CDD 数据契约（法源 §2.1 / §2.3 / §3.1）。

所有对象 ``frozen=True, slots=True``；``to_json_dict()`` 提供规范化快照，
求解器据此产出可逐字节复现的布局树。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .errors import SchemaError

__all__ = [
    "CONDITION_FIELDS",
    "TABLE_FIELDS",
    "FALLBACK_LEVELS",
    "M1",
    "M2",
    "M2_SURVIVAL",
    "M3",
    "OPTIONAL",
    "OPERATORS",
    "TIERS",
    "Condition",
    "ConditionTable",
    "FallbackLevel",
    "Instance",
    "LayoutNode",
    "Tier",
]


class Tier(str, Enum):
    M1 = "M1"
    M2 = "M2"
    M3 = "M3"
    OPTIONAL = "optional"


class FallbackLevel(str, Enum):
    L1 = "L1"
    L2 = "L2"
    L3 = "L3"
    L4 = "L4"


TIERS: tuple[str, ...] = tuple(t.value for t in Tier)
FALLBACK_LEVELS: tuple[str, ...] = tuple(f.value for f in FallbackLevel)
OPERATORS: tuple[str, ...] = ("eq", "neq", "gt", "gte", "lt", "lte", "in", "exists")

M1 = "M1"
M2 = "M2"
M3 = "M3"
OPTIONAL = "optional"

# 法源 §2.3：L4 静态安全面只对这些 M2 条件计数。
M2_SURVIVAL: frozenset[str] = frozenset({"C-EXIT", "C-HELP", "C-READONLY-CORE"})

_ID_RE = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*(?:-\d{3})?$")
_PATH_RE = re.compile(r"^[a-zA-Z_][\w.]*$")
_CONTEXT_RE = re.compile(r"^any$|^[a-zA-Z_][\w-]*=[\w.-]+$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")

#: Schema 字段白名单（fail-closed 依据，与法源 §2.1 表格逐项对应）。
CONDITION_FIELDS: frozenset[str] = frozenset(
    {
        "id",
        "desc",
        "tier",
        "subject",
        "operator",
        "threshold",
        "context",
        "weight",
        "source",
        "fallback",
        "owner",
        "version",
        "layout_role",
        "layout_visible",
    }
)
TABLE_FIELDS: frozenset[str] = frozenset({"version", "domain", "conditions"})


@dataclass(frozen=True, slots=True)
class Condition:
    """单条可验条件（法源 §2.1 的 12 个字段，禁止多余字段）。"""

    id: str
    desc: str
    tier: Tier
    subject: str
    operator: str
    threshold: Any
    context: str
    weight: float
    source: str
    fallback: FallbackLevel
    owner: str
    version: str
    layout_role: str = ""
    layout_visible: bool | None = None

    def __post_init__(self) -> None:
        if not _ID_RE.match(self.id):
            raise SchemaError(f"条件 id 非法：{self.id!r}")
        if not self.desc.strip():
            raise SchemaError(f"{self.id}: desc 不得为空")
        if not isinstance(self.tier, Tier):
            raise SchemaError(f"{self.id}: tier 必须是 Tier 枚举")
        if not isinstance(self.fallback, FallbackLevel):
            raise SchemaError(f"{self.id}: fallback 必须是 FallbackLevel 枚举")
        if not _PATH_RE.match(self.subject):
            raise SchemaError(f"{self.id}: subject 路径非法：{self.subject!r}")
        if self.operator not in OPERATORS:
            raise SchemaError(f"{self.id}: 非法 operator {self.operator!r}")
        if self.operator == "in":
            if not isinstance(self.threshold, (list, tuple)) or not self.threshold:
                raise SchemaError(f"{self.id}: in 的操作数必须是非空数组")
        elif isinstance(self.threshold, (dict, list, tuple)):
            raise SchemaError(f"{self.id}: 该 operator 不接受复合阈值")
        if not _CONTEXT_RE.match(self.context):
            raise SchemaError(f"{self.id}: context 必须是 any 或 key=value：{self.context!r}")
        if not 0.0 < self.weight <= 1.0:
            raise SchemaError(f"{self.id}: weight 必须落在 (0, 1]")
        if not self.source.strip() or not self.owner.strip():
            raise SchemaError(f"{self.id}: source / owner 不得为空")
        if not _SEMVER_RE.match(self.version):
            raise SchemaError(f"{self.id}: version 必须是 X.Y.Z：{self.version!r}")
        if self.layout_visible is not None and not self.layout_role:
            raise SchemaError(f"{self.id}: 声明 layout_visible 必须同时给 layout_role")

    def applicable(self, instance: Instance) -> bool:
        """context 不是 any 时必须与实例 context 相等。"""
        return self.context == "any" or self.context == instance.context

    def evaluate(self, instance: Instance) -> bool:
        """求值；调用方应先判 ``applicable()``。"""
        present = self.subject in instance.values
        if self.operator == "exists":
            return present and instance.values[self.subject] is not None
        if not present or instance.values[self.subject] is None:
            # 法源 G2：取不到值不等于零值，不命中。
            return False
        actual = instance.values[self.subject]
        try:
            if self.operator == "eq":
                return bool(actual == self.threshold)
            if self.operator == "neq":
                return bool(actual != self.threshold)
            if self.operator == "gt":
                return bool(actual > self.threshold)
            if self.operator == "gte":
                return bool(actual >= self.threshold)
            if self.operator == "lt":
                return bool(actual < self.threshold)
            if self.operator == "lte":
                return bool(actual <= self.threshold)
            if self.operator == "in":
                return bool(actual in self.threshold)
        except TypeError as exc:  # pragma: no cover - 类型错配由 Schema 前置拦截
            raise SchemaError(f"{self.id}: 比较类型不兼容：{exc}") from exc
        raise SchemaError(f"{self.id}: 未知 operator {self.operator!r}")

    def to_json_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "desc": self.desc,
            "tier": self.tier.value,
            "subject": self.subject,
            "operator": self.operator,
            "threshold": self.threshold,
            "context": self.context,
            "weight": self.weight,
            "source": self.source,
            "fallback": self.fallback.value,
            "owner": self.owner,
            "version": self.version,
        }
        if self.layout_role:
            out["layout_role"] = self.layout_role
        if self.layout_visible is not None:
            out["layout_visible"] = self.layout_visible
        return out


@dataclass(frozen=True, slots=True)
class ConditionTable:
    """条件表顶层：禁止额外键。"""

    version: str
    domain: str
    conditions: tuple[Condition, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not _SEMVER_RE.match(self.version):
            raise SchemaError(f"条件表 version 非法：{self.version!r}")
        if not self.domain.strip():
            raise SchemaError("domain 不得为空")
        ids = [c.id for c in self.conditions]
        if len(ids) != len(set(ids)):
            raise SchemaError("条件 id 重复")

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "domain": self.domain,
            "conditions": [c.to_json_dict() for c in self.conditions],
        }


@dataclass(frozen=True, slots=True)
class Instance:
    """求解实例：数据态 + 维度组合。"""

    instance_id: str
    values: dict[str, Any] = field(default_factory=dict)
    context: str = "any"
    dims: dict[str, str] = field(default_factory=dict)

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "values": dict(self.values),
            "context": self.context,
            "dims": dict(self.dims),
        }


@dataclass(frozen=True, slots=True)
class LayoutNode:
    """布局树节点；渲染层只负责绘制。"""

    role: str
    visible: bool = True
    enabled: bool = True
    children: tuple[LayoutNode, ...] = field(default_factory=tuple)

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "visible": self.visible,
            "enabled": self.enabled,
            "children": [c.to_json_dict() for c in self.children],
        }
