"""生产级业务表逐表验收回归（法源 §10）。"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "examples" / "cdd" / "production" / "manifest.json"


def _load_script(name: str, filename: str) -> ModuleType:
    path = ROOT / "scripts" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


acceptance = _load_script("nova_gui_acceptance", "acceptance.py")


def test_generated_production_tables_have_no_drift() -> None:
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "gen_production_tables.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "生成物漂移：0/" in proc.stdout


def test_core_acceptance_passes_all_tables(tmp_path: Path) -> None:
    report = acceptance.run_acceptance(MANIFEST, tmp_path / "core")
    assert report["summary"]["tables"] >= 5
    assert report["summary"]["failed"] == 0
    assert report["gui_mode"] == "off"
    for row in report["tables"]:
        assert row["status"] == "PASS", row["failed_checks"]
        assert row["checks"]["gui_render"] == "skip"
        assert row["rendered_missing"] == "未知"
        assert row["boundary_coverage"] >= 0.90


def test_gui_acceptance_passes_all_tables(tmp_path: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6.QtQml")
    report = acceptance.run_acceptance(MANIFEST, tmp_path / "gui", gui=True)
    assert report["summary"]["failed"] == 0
    assert report["gui_mode"] == "on"
    for row in report["tables"]:
        assert row["checks"]["gui_render"] is True, row["id"]
