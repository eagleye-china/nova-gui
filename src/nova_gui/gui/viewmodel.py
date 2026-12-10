"""CDD 视图模型：把求解结果映射为 QML 可消费的规范化数据（法源 §6 S5）。

本模块属于 ``[gui]`` extra，只有 PySide6 存在时才导入；CDD 内核不依赖 Qt。
界面只呈现求解器给出的布局树与算分结果，不自行判定业务条件。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from ..cdd import Instance, compute_score, drill_fallback, parse_table, solve, validate_table
from ..cdd.audit import render_value
from ..cdd.contract import ConditionTable, FallbackLevel, LayoutNode
from ..cdd.errors import CDDError, SchemaError
from ..cdd.solver import SolveResult

#: 四级兜底场景与求解器 ``solve`` 参数同源（法源 §2.3）。
_LEVEL_KWARGS: dict[FallbackLevel, dict[str, Any]] = {
    FallbackLevel.L1: {},
    FallbackLevel.L2: {"non_core_timeout": True},
    FallbackLevel.L3: {"health_failures": 2},
    FallbackLevel.L4: {"solver_error": True},
}


def _flatten_layout(node: LayoutNode, depth: int = 0) -> list[dict[str, Any]]:
    """布局树摊平为 QML Repeater 可消费的行；隐藏节点保留以便留痕。"""
    row: dict[str, Any] = {
        "role": node.role,
        "visible": node.visible,
        "enabled": node.enabled,
        "depth": depth,
        "state": "可见" if node.visible else "隐藏",
    }
    rows = [row]
    for child in node.children:
        rows.extend(_flatten_layout(child, depth + 1))
    return rows


def _threshold_text(value: Any) -> str:
    if isinstance(value, (str, int, float, bool)):
        return render_value(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


class CddViewModel(QObject):
    """QML 与 CDD 内核之间唯一的适配层。"""

    dataChanged = Signal()
    statusChanged = Signal()
    fallbackChanged = Signal()
    pathsChanged = Signal()

    def __init__(
        self,
        table_path: str | Path = "",
        instance_path: str | Path = "",
        *,
        component_version: str = "1.0.0",
        threshold: float = 0.85,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._table_path = str(table_path)
        self._instance_path = str(instance_path)
        self._component_version = component_version
        self._threshold = threshold
        self._level = FallbackLevel.L1
        self._table: ConditionTable | None = None
        self._instance: Instance | None = None
        self._result: SolveResult | None = None
        self._status = "尚未加载条件表"
        self._has_data = False
        self._domain = ""
        self._table_version = ""
        self._instance_id = ""
        self._decidable_rate = 0.0
        self._condition_count = 0
        self._layout_rows: list[dict[str, Any]] = []
        self._condition_rows: list[dict[str, Any]] = []
        self._drill_rows: list[dict[str, Any]] = []
        self._value_rows: list[dict[str, Any]] = []
        self._verdict: dict[str, Any] = {}
        self._reasons: list[str] = []
        self._hits: list[str] = []
        self._misses: list[str] = []
        self._deferred: list[str] = []
        self._signals: list[str] = []
        self._score = 0.0
        self._qualified = False

    # ---- QML 属性 ----
    def _get_title(self) -> str:
        return f"CDD 生成式 UI · {self._domain or '未加载'}"

    def _get_status(self) -> str:
        return self._status

    def _get_has_data(self) -> bool:
        return self._has_data

    def _get_domain(self) -> str:
        return self._domain

    def _get_table_version(self) -> str:
        return self._table_version

    def _get_instance_id(self) -> str:
        return self._instance_id

    def _get_decidable_rate(self) -> float:
        return self._decidable_rate

    def _get_condition_count(self) -> int:
        return self._condition_count

    def _get_score(self) -> float:
        return self._score

    def _get_threshold(self) -> float:
        return self._threshold

    def _get_qualified(self) -> bool:
        return self._qualified

    def _get_fallback_level(self) -> str:
        return self._level.value

    def _get_fallback_levels(self) -> list[str]:
        return [level.value for level in FallbackLevel]

    def _get_table_path(self) -> str:
        return self._table_path

    def _get_instance_path(self) -> str:
        return self._instance_path

    def _get_layout_rows(self) -> list[dict[str, Any]]:
        return self._layout_rows

    def _get_condition_rows(self) -> list[dict[str, Any]]:
        return self._condition_rows

    def _get_drill_rows(self) -> list[dict[str, Any]]:
        return self._drill_rows

    def _get_value_rows(self) -> list[dict[str, Any]]:
        return self._value_rows

    def _get_verdict(self) -> dict[str, Any]:
        return self._verdict

    def _get_reasons(self) -> list[str]:
        return self._reasons

    def _get_hits(self) -> list[str]:
        return self._hits

    def _get_misses(self) -> list[str]:
        return self._misses

    def _get_deferred(self) -> list[str]:
        return self._deferred

    def _get_signals(self) -> list[str]:
        return self._signals

    title = Property(str, _get_title, notify=dataChanged)
    status = Property(str, _get_status, notify=statusChanged)
    hasData = Property(bool, _get_has_data, notify=dataChanged)
    domain = Property(str, _get_domain, notify=dataChanged)
    tableVersion = Property(str, _get_table_version, notify=dataChanged)
    instanceId = Property(str, _get_instance_id, notify=dataChanged)
    decidableRate = Property(float, _get_decidable_rate, notify=dataChanged)
    conditionCount = Property(int, _get_condition_count, notify=dataChanged)
    score = Property(float, _get_score, notify=dataChanged)
    threshold = Property(float, _get_threshold, notify=dataChanged)
    qualified = Property(bool, _get_qualified, notify=dataChanged)
    fallbackLevel = Property(str, _get_fallback_level, notify=fallbackChanged)
    fallbackLevels = Property(list, _get_fallback_levels, constant=True)
    tablePath = Property(str, _get_table_path, notify=pathsChanged)
    instancePath = Property(str, _get_instance_path, notify=pathsChanged)
    layoutRows = Property(list, _get_layout_rows, notify=dataChanged)
    conditionRows = Property(list, _get_condition_rows, notify=dataChanged)
    drillRows = Property(list, _get_drill_rows, notify=dataChanged)
    valueRows = Property(list, _get_value_rows, notify=dataChanged)
    verdict = Property(dict, _get_verdict, notify=dataChanged)
    reasons = Property(list, _get_reasons, notify=dataChanged)
    hits = Property(list, _get_hits, notify=dataChanged)
    misses = Property(list, _get_misses, notify=dataChanged)
    deferred = Property(list, _get_deferred, notify=dataChanged)
    signals = Property(list, _get_signals, notify=dataChanged)

    # ---- 数据装配 ----
    def _build_condition_rows(
        self,
        table: ConditionTable,
        instance: Instance,
        result: SolveResult,
        visible_by_role: dict[str, bool],
    ) -> list[dict[str, Any]]:
        hits = set(result.hits)
        misses = set(result.misses)
        deferred = set(result.deferred)
        rows: list[dict[str, Any]] = []
        for condition in table.conditions:
            if not condition.applicable(instance):
                state = "不适用"
            elif condition.id in deferred:
                state = "让渡"
            elif condition.id in hits:
                state = "命中"
            elif condition.id in misses:
                state = "未命中"
            else:
                state = "未求值"
            role = condition.layout_role
            rows.append(
                {
                    "id": condition.id,
                    "desc": condition.desc,
                    "tier": condition.tier.value,
                    "weight": round(condition.weight, 4),
                    "subject": condition.subject,
                    "operator": condition.operator,
                    "threshold": _threshold_text(condition.threshold),
                    "actual": render_value(instance.values.get(condition.subject)),
                    "state": state,
                    "fallback": condition.fallback.value,
                    "layout_role": role,
                    "visible": visible_by_role.get(role) if role else None,
                    "source": condition.source,
                    "owner": condition.owner,
                }
            )
        return rows

    def _recompute(self) -> None:
        table_path = Path(self._table_path)
        instance_path = Path(self._instance_path)
        payload = json.loads(table_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise SchemaError("条件表顶层必须是 JSON 对象")
        table = parse_table(payload)
        report = validate_table(table)
        if not report.ok:
            raise SchemaError("; ".join(report.issues))

        raw_instance = json.loads(instance_path.read_text(encoding="utf-8"))
        if not isinstance(raw_instance, dict):
            raise SchemaError("实例顶层必须是 JSON 对象")
        instance = Instance(
            instance_id=str(raw_instance.get("instance_id", "I-0001")),
            values=dict(raw_instance.get("values", {})),
            context=str(raw_instance.get("context", "any")),
            dims=dict(raw_instance.get("dims", {})),
        )
        result = solve(
            table,
            instance,
            component_version=self._component_version,
            **_LEVEL_KWARGS[self._level],
        )
        verdict = compute_score(table, result, instance, threshold=self._threshold)
        records = drill_fallback(table, instance)

        self._table = table
        self._instance = instance
        self._result = result
        self._domain = table.domain
        self._table_version = table.version
        self._instance_id = instance.instance_id
        self._decidable_rate = report.decidable_rate
        self._condition_count = len(table.conditions)
        self._layout_rows = _flatten_layout(result.layout)
        visible_by_role = {
            row["role"]: bool(row["visible"])
            for row in self._layout_rows
            if row["depth"] > 0
        }
        self._condition_rows = self._build_condition_rows(table, instance, result, visible_by_role)
        self._drill_rows = [record.to_json_dict() for record in records]
        self._value_rows = [
            {"key": key, "value": render_value(value)}
            for key, value in sorted(instance.values.items())
        ]
        self._verdict = verdict.to_json_dict()
        self._reasons = list(verdict.reasons)
        self._hits = list(result.hits)
        self._misses = list(result.misses)
        self._deferred = list(result.deferred)
        self._signals = [
            f"{record.expected_level.value}→{record.actual_level.value} · {record.signal}"
            for record in records
        ]
        self._score = verdict.score
        self._qualified = verdict.qualified
        self._has_data = True
        self._status = (
            f"就绪 · {self._domain} · {self._level.value} · "
            f"命中 {len(result.hits)} / 让渡 {len(result.deferred)}"
        )
        self._emit_changed()

    def _fail(self, exc: Exception) -> None:
        self._has_data = False
        self._layout_rows = []
        self._condition_rows = []
        self._drill_rows = []
        self._value_rows = []
        self._verdict = {}
        self._reasons = []
        self._hits = []
        self._misses = []
        self._deferred = []
        self._signals = []
        self._score = 0.0
        self._qualified = False
        self._status = f"加载失败：{exc}"
        self._emit_changed()

    def _emit_changed(self) -> None:
        self.statusChanged.emit()
        self.fallbackChanged.emit()
        self.dataChanged.emit()

    # ---- QML 可调用槽 ----
    @Slot(str, str)
    def load(self, table_path: str, instance_path: str) -> None:
        """重新加载条件表与实例；失败时清空显示，不保留上一轮结果。"""
        self._table_path = table_path
        self._instance_path = instance_path
        self.pathsChanged.emit()
        try:
            self._recompute()
        except (CDDError, OSError, ValueError) as exc:
            self._fail(exc)

    @Slot(str)
    def setFallback(self, level: str) -> None:
        """切换 L1–L4 并重算；非法级别只写状态，不破坏现有数据。"""
        try:
            target = FallbackLevel(level)
        except ValueError:
            self._status = f"未知降级级别：{level}"
            self.statusChanged.emit()
            return
        self._level = target
        try:
            self._recompute()
        except (CDDError, OSError, ValueError) as exc:
            self._fail(exc)

    @Slot()
    def refresh(self) -> None:
        """按当前路径与级别重算。"""
        try:
            self._recompute()
        except (CDDError, OSError, ValueError) as exc:
            self._fail(exc)

    @Slot(str)
    def renderValue(self, path: str) -> str:
        """缺失值渲染为「未知」，由 CDD 守卫保证不出现假零值。"""
        if self._instance is None:
            return render_value(None)
        return render_value(self._instance.values.get(path))


__all__ = ["CddViewModel"]
