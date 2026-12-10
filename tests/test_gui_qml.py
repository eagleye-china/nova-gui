"""QML 渲染层 offscreen 冒烟（无 Qt 环境自动跳过）。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtQml")

from PySide6.QtCore import QObject, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

from nova_gui.gui.app import QML_PATH  # noqa: E402
from nova_gui.gui.viewmodel import CddViewModel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "examples" / "cdd" / "order_table.json"
INSTANCE = ROOT / "examples" / "cdd" / "order_instance.json"


def test_qml_root_binds_view_model() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    engine = QQmlApplicationEngine()
    engine.load(QUrl.fromLocalFile(str(QML_PATH)))
    roots = engine.rootObjects()
    assert roots, "QML 根对象创建失败"
    root = roots[0]
    assert root.objectName() == "cddWindow"

    vm = CddViewModel(TABLE, INSTANCE)
    root.setProperty("vm", vm)
    vm.load(str(TABLE), str(INSTANCE))
    app.processEvents()

    assert root.findChild(QObject, "levelBox") is not None
    counts = {
        name: root.findChild(QObject, name).property("count")
        for name in ("layoutRepeater", "conditionRepeater", "valueRepeater", "drillRepeater")
    }
    assert counts["layoutRepeater"] == len(vm.layoutRows) == 8
    assert counts["conditionRepeater"] == len(vm.conditionRows) == 7
    assert counts["valueRepeater"] == len(vm.valueRows) == 6
    assert counts["drillRepeater"] == len(vm.drillRows) == 4

    score = root.findChild(QObject, "scoreLabel")
    verdict = root.findChild(QObject, "verdictLabel")
    assert "95.0%" in score.property("text")
    assert verdict.property("text") == "达标"

    vm.setFallback("L4")
    app.processEvents()
    assert "80.0%" in score.property("text")
    assert verdict.property("text") == "未达标"
    engine.deleteLater()


def test_qmllint_has_no_warnings() -> None:
    import PySide6  # noqa: PLC0415

    candidates = [
        Path(PySide6.__file__).resolve().parent / "qmllint.exe",
        Path(PySide6.__file__).resolve().parent / "qmllint",
    ]
    exe = next((p for p in candidates if p.is_file()), None)
    if exe is None:
        pytest.skip("qmllint 不可用")
    proc = subprocess.run(
        [str(exe), str(QML_PATH)],
        capture_output=True,
        text=True,
        check=False,
    )
    combined = proc.stdout + proc.stderr
    assert proc.returncode == 0, combined
    assert "Warning:" not in combined, combined
    assert "Error:" not in combined, combined


def test_gui_entry_point_smoke(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "src" / "nova_gui" / "main.py"), "--gui", "--gui-smoke-ms", "250"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
