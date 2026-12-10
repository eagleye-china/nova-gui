"""实例台账与边界覆盖率（法源 §4.1 / §8.3–8.4）。"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

from .contract import Instance

__all__ = [
    "DEFAULT_DIMENSIONS",
    "LedgerEntry",
    "InstanceLedger",
    "enumerate_instances",
]

# 法源 §8.3：数据态 × 视口 × 权限 × 语言 × 主题
DEFAULT_DIMENSIONS: dict[str, tuple[str, ...]] = {
    "data": ("normal", "empty", "loading", "failed", "partial", "overflow"),
    "viewport": ("xs", "sm", "md", "lg", "xl"),
    "permission": ("readonly", "edit", "approve", "admin"),
    "locale": ("zh-CN", "en-US"),
    "theme": ("light", "dark", "high-contrast"),
}


@dataclass(frozen=True, slots=True)
class LedgerEntry:
    """单实例的期望 / 实际 / 状态记录。"""

    instance_id: str
    dims: dict[str, str]
    expected: tuple[str, ...] = field(default_factory=tuple)
    actual: tuple[str, ...] = field(default_factory=tuple)
    status: str = "pass"
    covered: bool = True
    deferred: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.status not in ("pass", "degrade", "fail"):
            raise ValueError(f"非法 status {self.status!r}")
        if not self.covered and self.status == "pass":
            raise ValueError("未覆盖实例不得记为 pass")

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "dims": dict(self.dims),
            "expected": list(self.expected),
            "actual": list(self.actual),
            "status": self.status,
            "covered": self.covered,
            "deferred": list(self.deferred),
        }


def enumerate_instances(
    dimensions: dict[str, tuple[str, ...]] | None = None,
) -> tuple[Instance, ...]:
    """按维度笛卡尔积生成实例，顺序稳定（维度名排序 + 取值原序）。"""
    dims = dimensions or DEFAULT_DIMENSIONS
    names = sorted(dims)
    combos = itertools.product(*(dims[name] for name in names))
    return tuple(
        Instance(instance_id=f"I-{idx:04d}", dims=dict(zip(names, values, strict=True)))
        for idx, values in enumerate(combos, start=1)
    )


class InstanceLedger:
    """台账容器；覆盖率按「已定义判定口径实例数 / 实例总量」计算。"""

    __slots__ = ("_entries",)

    def __init__(self, entries: list[LedgerEntry] | None = None) -> None:
        self._entries = list(entries or [])

    def add(self, entry: LedgerEntry) -> None:
        ids = {e.instance_id for e in self._entries}
        if entry.instance_id in ids:
            raise ValueError(f"实例 ID 重复：{entry.instance_id}")
        self._entries.append(entry)

    @property
    def entries(self) -> tuple[LedgerEntry, ...]:
        return tuple(self._entries)

    @property
    def total(self) -> int:
        return len(self._entries)

    @property
    def covered(self) -> int:
        return sum(1 for e in self._entries if e.covered)

    @property
    def boundary_coverage(self) -> float:
        return 0.0 if self.total == 0 else self.covered / self.total

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "covered": self.covered,
            "boundary_coverage": self.boundary_coverage,
            "entries": [e.to_json_dict() for e in self._entries],
        }
