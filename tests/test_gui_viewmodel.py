"""CDD → QML 视图模型回归（需 ``nova-gui[gui]``，无 Qt 环境自动跳过）。"""
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6.QtCore")

from nova_gui.gui.viewmodel import CddViewModel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "examples" / "cdd" / "order_table.json"
INSTANCE = ROOT / "examples" / "cdd" / "order_instance.json"


def test_view_model_projects_solver_output() -> None:
    vm = CddViewModel(TABLE, INSTANCE)
    assert vm.hasData is False
    vm.load(str(TABLE), str(INSTANCE))
    assert vm.hasData is True
    assert vm.domain == "order"
    assert vm.instanceId == "I-0001"
    assert vm.score == pytest.approx(0.95)
    assert vm.qualified is True
    assert vm.layoutRows[0]["role"] == "root"
    assert len(vm.conditionRows) == 7
    assert len(vm.valueRows) == 6
    assert len(vm.drillRows) == 4
    assert [record["actual_level"] for record in vm.drillRows] == ["L1", "L2", "L3", "L4"]


def test_view_model_missing_value_is_unknown() -> None:
    vm = CddViewModel(TABLE, INSTANCE)
    vm.load(str(TABLE), str(INSTANCE))
    assert vm.renderValue("order.status") == "paid"
    assert vm.renderValue("not.present") == "未知"
    assert all(row["value"] != "0" for row in vm.valueRows)


def test_view_model_l4_defers_and_updates_score() -> None:
    vm = CddViewModel(TABLE, INSTANCE)
    vm.load(str(TABLE), str(INSTANCE))
    vm.setFallback("L4")
    assert vm.fallbackLevel == "L4"
    assert vm.score == pytest.approx(0.80)
    assert "C-ORDER-002" in vm.deferred
    assert "C-ORDER-003" in vm.deferred
    assert "C-READONLY-CORE" not in vm.deferred
    assert vm.qualified is False


def test_view_model_invalid_level_keeps_last_good_data() -> None:
    vm = CddViewModel(TABLE, INSTANCE)
    vm.load(str(TABLE), str(INSTANCE))
    vm.setFallback("L9")
    assert "未知降级级别" in vm.status
    assert vm.hasData is True
    assert vm.fallbackLevel == "L1"


def test_view_model_failure_clears_rows() -> None:
    vm = CddViewModel(TABLE, INSTANCE)
    vm.load(str(TABLE), str(INSTANCE))
    vm.load(str(TABLE), str(TABLE.parent / "missing_instance.json"))
    assert vm.hasData is False
    assert "加载失败" in vm.status
    assert vm.layoutRows == []
    assert vm.valueRows == []
