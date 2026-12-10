"""CLI 入口回归（法源 V2.0 §6：空壳 main.py 已退场）。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from nova_gui import __version__
from nova_gui.main import run

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "examples" / "cdd" / "order_table.json"
INSTANCE = ROOT / "examples" / "cdd" / "order_instance.json"


def test_cli_solves_example(capsys: pytest.CaptureFixture[str]) -> None:
    code = run(["--table", str(TABLE), "--instance", str(INSTANCE), "--drill"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"]["decidable_rate"] == 1.0
    assert payload["solve"]["fallback_level"] == "L1"
    assert payload["verdict"]["qualified"] is True
    assert [d["actual_level"] for d in payload["drill"]] == ["L1", "L2", "L3", "L4"]


def test_cli_fail_on_unqualified(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad_instance.json"
    bad.write_text(
        json.dumps(
            {
                "instance_id": "I-BAD",
                "values": {
                    "order.status": "paid",
                    "help.available": True,
                    "user.role": "edit",
                    "order.total": 10,  # M1 风控条件未命中
                },
            }
        ),
        encoding="utf-8",
    )
    args = ["--table", str(TABLE), "--instance", str(bad), "--fail-on-unqualified"]
    assert run(args) == 1
    capsys.readouterr()
    assert run(args[:-1]) == 0  # 不加 --fail-on-unqualified 仅报告不阻断


def test_cli_rejects_bad_schema(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "bad_table.json"
    payload = json.loads(TABLE.read_text(encoding="utf-8"))
    payload["conditions"][0]["weight"] = 0.9
    bad.write_text(json.dumps(payload), encoding="utf-8")
    code = run(["--table", str(bad), "--instance", str(INSTANCE)])
    assert code == 2
    assert "权重合计" in capsys.readouterr().err


def test_entry_point_runs_as_plain_script(tmp_path: Path) -> None:
    """直接运行源文件（无包上下文、无 PYTHONPATH、任意 cwd）必须可用。"""
    env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPATH"}
    proc = subprocess.run(
        [sys.executable, str(ROOT / "src" / "nova_gui" / "main.py"), "--version"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert __version__ in proc.stdout
