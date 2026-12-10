"""CDD 治理与工程反向锁（法源 V2.0 §5 / §6 / §7）。"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from nova_gui import __version__
from nova_gui.cdd import (
    AUTHORITATIVE,
    DEFAULT_DIMENSIONS,
    DERIVED,
    LOCAL,
    InstanceLedger,
    LedgerEntry,
    StateAudit,
    WriteRequest,
    enumerate_instances,
    render_value,
)
from nova_gui.cdd.errors import StateAuditError

ROOT = Path(__file__).resolve().parent.parent


def test_version_single_source() -> None:
    # 不硬编码版本号：升版只改 __about__.py，本测试与 CLI 入口自动跟随。
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r"^dynamic\s*=\s*\[\s*\"version\"\s*\]", pyproject, re.M)
    assert 'attr = "nova_gui.__about__.__version__"' in pyproject
    assert re.search(r'^version\s*=\s*"', pyproject, re.M) is None


def test_runtime_dependencies_are_empty() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r"^dependencies\s*=\s*\[\s*\]", pyproject, re.M)
    assert "PySide6>=6.12.0" in pyproject  # 只在 [gui] extra


def test_state_audit_blocks_authoritative_write() -> None:
    audit = StateAudit({"db.orders.total": AUTHORITATIVE})
    with pytest.raises(StateAuditError, match="只读"):
        audit.authorize(WriteRequest(AUTHORITATIVE, "db.orders.total", "frontend"))


def test_state_audit_blocks_cross_layer_write() -> None:
    audit = StateAudit({"cart.count": LOCAL})
    with pytest.raises(StateAuditError, match="越界写入"):
        audit.authorize(WriteRequest(DERIVED, "cart.count", "recompute"))


def test_derived_only_recompute_may_write() -> None:
    audit = StateAudit({"cart.total": DERIVED})
    audit.authorize(WriteRequest(DERIVED, "cart.total", "recompute"))
    with pytest.raises(StateAuditError, match="recompute"):
        audit.authorize(WriteRequest(DERIVED, "cart.total", "frontend"))


def test_unknown_path_is_denied() -> None:
    audit = StateAudit()
    with pytest.raises(StateAuditError, match="没有归属声明"):
        audit.authorize(WriteRequest(LOCAL, "mystery.path", "frontend"))


def test_no_fake_zero() -> None:
    assert render_value(None) == "未知"
    assert render_value(None) != "0"
    assert render_value(0) == "0"
    audit = StateAudit()
    with pytest.raises(StateAuditError, match="假零值"):
        audit.assert_no_fake_zero(None, "0")
    audit.assert_no_fake_zero(None, "未知")


def test_dimension_enumeration_is_720() -> None:
    instances = enumerate_instances()
    assert len(instances) == 720
    assert instances[0].instance_id == "I-0001"
    assert instances[-1].instance_id == "I-0720"
    expected = 1
    for values in DEFAULT_DIMENSIONS.values():
        expected *= len(values)
    assert expected == len(instances)


def test_ledger_coverage_math() -> None:
    ledger = InstanceLedger()
    ledger.add(LedgerEntry("I-0001", {"data": "normal"}))
    ledger.add(LedgerEntry("I-0002", {"data": "empty"}, covered=False, status="degrade"))
    assert ledger.total == 2
    assert ledger.covered == 1
    assert ledger.boundary_coverage == pytest.approx(0.5)


def test_ledger_rejects_duplicate_id() -> None:
    ledger = InstanceLedger([LedgerEntry("I-0001", {"data": "normal"})])
    with pytest.raises(ValueError, match="重复"):
        ledger.add(LedgerEntry("I-0001", {"data": "empty"}))


def test_historical_v1_document_untouched() -> None:
    """V1.0 原件逐字保留（史料不回改）。"""
    import hashlib

    path = ROOT / "docs" / "生成式UI-企业级旗舰版最终落地实施方案.md"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == "28c1e1a7c9c56af29107cc9a0ecd2c59460522b6e21bb496e3f042bb3f042a63"
