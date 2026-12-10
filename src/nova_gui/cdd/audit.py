"""状态分层守卫与假零值红线（法源 §5 / G2）。

权威来源只读、派生状态可重算、界面局部态可弃。
与 NDD 的 ``ExecutionGuard`` 同构：守卫自己判定，不信任调用方传入的“允许”标志。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import StateAuditError

__all__ = [
    "AUTHORITATIVE",
    "DERIVED",
    "LOCAL",
    "LAYERS",
    "StateAudit",
    "render_value",
]

AUTHORITATIVE = "authoritative"
DERIVED = "derived"
LOCAL = "local"
LAYERS: tuple[str, ...] = (AUTHORITATIVE, DERIVED, LOCAL)

_FAKE_ZERO_TOKENS: frozenset[str] = frozenset({"", "--", "0", "null", "None"})


@dataclass(frozen=True, slots=True)
class WriteRequest:
    """一次写动作的声明；归属由 ``StateAudit`` 自己比对。"""

    layer: str
    path: str
    actor: str


def render_value(value: Any) -> str:
    """取不到值必须渲染为「未知」，不得用 0 / 空串冒充正常值。"""
    return "未知" if value is None else str(value)


class StateAudit:
    """按路径归属表拦截越界写入。

    ``ownership`` 是形如 ``{"db.orders.total": AUTHORITATIVE}`` 的声明；
    未声明路径一律拒绝（fail-closed）。
    """

    __slots__ = ("_ownership",)

    def __init__(self, ownership: dict[str, str] | None = None) -> None:
        self._ownership = dict(ownership or {})

    @property
    def ownership(self) -> dict[str, str]:
        return dict(self._ownership)

    def authorize(self, request: WriteRequest) -> None:
        if request.layer not in LAYERS:
            raise StateAuditError(f"未知状态层 {request.layer!r}")
        declared = self._ownership.get(request.path)
        if declared is None:
            raise StateAuditError(f"路径 {request.path!r} 没有归属声明，拒绝写入")
        if declared is not request.layer:
            raise StateAuditError(
                f"越界写入：{request.path!r} 归属 {declared}，实试写 {request.layer}"
            )
        if declared is AUTHORITATIVE:
            raise StateAuditError("权威来源只读，禁止任何写入")
        if declared is DERIVED and request.actor != "recompute":
            raise StateAuditError("派生状态只能由 recompute 重算写入")

    def assert_no_fake_zero(self, value: Any, rendered: str) -> None:
        """值缺失时渲染结果不得是假零值 token。"""
        if value is None and rendered in _FAKE_ZERO_TOKENS:
            raise StateAuditError(f"假零值：缺失值被渲染为 {rendered!r}")
