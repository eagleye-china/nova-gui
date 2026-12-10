"""nova-gui 权威门禁（``python scripts/check_all.py``）。

法源：`docs/生成式UI-企业级旗舰版落地实施方案.md` V2.0 §6.1 / §6.2 / §7.1。

- 解析法源里的 G1–G3 / S1–S6 / M1–M3 / L1–L4 / C1–C8，与代码逐项比对；
- AST 守卫：``nova_gui.cdd`` 不得依赖第三方运行时包，也不得依赖 NDD/IDD/PySide6；
- 静态守卫：绕过开关、假零值、版本双真相源；
- 动态守卫：四级兜底演练 + 黄金用例逐字节确定性；
- 默认跑全量 pytest；``--fast`` 跳过外部工具（pre-commit 早失败用）。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "nova_gui"
CDD = SRC / "cdd"
LAW_FILE = ROOT / "docs" / "生成式UI-企业级旗舰版落地实施方案.md"
HISTORICAL = ROOT / "docs" / "生成式UI-企业级旗舰版最终落地实施方案.md"
HISTORICAL_SHA256 = "28c1e1a7c9c56af29107cc9a0ecd2c59460522b6e21bb496e3f042bb3f042a63"
EXAMPLE_TABLE = ROOT / "examples" / "cdd" / "order_table.json"
GUI_DIR = SRC / "gui"
GUI_QML = SRC / "qml" / "main.qml"
PROD_MANIFEST = ROOT / "examples" / "cdd" / "production" / "manifest.json"
GEN_PRODUCTION = ROOT / "scripts" / "gen_production_tables.py"
ACCEPTANCE = ROOT / "scripts" / "acceptance.py"

GUARD_ANCHORS: dict[str, tuple[str, str]] = {
    "G1": ("validate.py", "SUBJECTIVE_WORDS"),
    "G2": ("audit.py", "class StateAudit"),
    "G3": ("solver.py", "class DrillRecord"),
}
SEGMENT_ANCHORS: dict[str, tuple[str, str]] = {
    "S1": ("validate.py", "def parse_table"),
    "S2": ("validate.py", "def validate_table"),
    "S3": ("solver.py", "def solve"),
    "S4": ("ledger.py", "def enumerate_instances"),
    "S5": ("contract.py", "class LayoutNode"),
    "S6": ("score.py", "class Verdict"),
}
_FORBIDDEN_TOKENS = (
    "disable_gate",
    "admin_bypass",
    "force_execute",
    "skip_gate",
    "gate_off",
    "if special_case",
)
_PHANTOM_DEPS = ("nova_ndd", "nova_idd", "PySide6", "openai", "markdown")


def _parse_law(text: str) -> dict[str, frozenset[str]]:
    return {
        "G": frozenset(re.findall(r"\|\s*\*\*(G[1-3])\*\*", text)),
        "S": frozenset(re.findall(r"\|\s*\*\*(S[1-6])\*\*", text)),
        "M": frozenset(re.findall(r"`(M[1-3])`", text)),
        "L": frozenset(re.findall(r"\|\s*\*\*(L[1-4])\b", text)),
        "C": frozenset(re.findall(r"\|\s*\*\*(C[1-8])\*\*", text)),
    }


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    out: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.append(node.module)
    return out


def _checks(fast: bool) -> list[tuple[str, bool, str]]:
    results: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, bool(ok), detail))

    # ---- 法源与史料 ----
    add("V2.0 法源文件在位", LAW_FILE.is_file(), LAW_FILE.name)
    add("V1.0 史料在位", HISTORICAL.is_file())
    if HISTORICAL.is_file():
        digest = hashlib.sha256(HISTORICAL.read_bytes()).hexdigest()
        add("V1.0 史料哈希未变", digest == HISTORICAL_SHA256, digest[:16])
    law_text = LAW_FILE.read_text(encoding="utf-8") if LAW_FILE.is_file() else ""
    law = _parse_law(law_text)
    add("法源 G1–G3 完整", law["G"] == frozenset(GUARD_ANCHORS), str(sorted(law["G"])))
    add("法源 S1–S6 完整", law["S"] == frozenset(SEGMENT_ANCHORS), str(sorted(law["S"])))
    add("法源 C1–C8 完整", law["C"] == frozenset(f"C{i}" for i in range(1, 9)))
    add("示例条件表在位", EXAMPLE_TABLE.is_file())

    sys.path.insert(0, str(ROOT / "src"))
    try:
        import nova_gui as pkg  # noqa: PLC0415
        from nova_gui import cdd  # noqa: PLC0415
    except Exception as exc:  # pragma: no cover
        add("核心包可导入", False, repr(exc))
        return results
    add("核心包可导入", True, f"v{pkg.__version__} / __all__={len(cdd.__all__)}")
    add(
        "法源 M1–M3 ↔ Tier",
        law["M"] == frozenset(t.value for t in cdd.Tier if t.value.startswith("M")),
        str(sorted(law["M"])),
    )
    add("法源 L1–L4 ↔ FallbackLevel", law["L"] == frozenset(f.value for f in cdd.FallbackLevel))

    # ---- GUI 渲染链（无 Qt 环境也做静态核验）----
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    gui_files = [GUI_DIR / n for n in ("__init__.py", "app.py", "viewmodel.py")] + [GUI_QML]
    add("QML 渲染层文件在位", all(p.is_file() for p in gui_files), str(GUI_QML.name))
    main_text = (SRC / "main.py").read_text(encoding="utf-8")
    qml_text = GUI_QML.read_text(encoding="utf-8") if GUI_QML.is_file() else ""
    viewmodel_text = (
        (GUI_DIR / "viewmodel.py").read_text(encoding="utf-8")
        if (GUI_DIR / "viewmodel.py").is_file()
        else ""
    )
    contract_text = (CDD / "contract.py").read_text(encoding="utf-8")
    add(
        "S5 渲染链闭合（LayoutNode → QML）",
        "class LayoutNode" in contract_text
        and "def to_json_dict" in contract_text
        and "_flatten_layout" in viewmodel_text
        and "root.vm.layoutRows" in qml_text,
    )
    init_text = (SRC / "__init__.py").read_text(encoding="utf-8")
    add(
        "GUI 延迟导入 PySide6",
        '"--gui"' in main_text
        and "from nova_gui.gui.app import" in main_text
        and "import PySide6" not in main_text
        and "from PySide6" not in main_text
        and "import PySide6" not in init_text
        and "from PySide6" not in init_text,
    )
    add(
        "缺失值经 render_value 进入 QML",
        "render_value" in viewmodel_text and "root.vm.valueRows" in qml_text,
    )
    add("QML vm 作用域限定", "property var vm: null" in qml_text and "root.vm." in qml_text)
    add("QML 资源登记进包", '"qml/*.qml"' in pyproject)
    add("生产级条件表 manifest 在位", PROD_MANIFEST.is_file())
    drift = subprocess.run(
        [sys.executable, str(GEN_PRODUCTION), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    drift_lines = (drift.stdout or "").strip().splitlines()
    add(
        "生产级条件表生成物零漂移",
        drift.returncode == 0,
        drift_lines[-1] if drift_lines else "",
    )

    # ---- 锚点落点 ----
    for number, (filename, anchor) in {**GUARD_ANCHORS, **SEGMENT_ANCHORS}.items():
        path = CDD / filename
        add(
            f"锚点 {number} → {filename}",
            path.is_file() and anchor in path.read_text(encoding="utf-8"),
            anchor,
        )

    # ---- 版本与依赖 ----
    single_source = (
        re.search(r"^dynamic\s*=\s*\[\s*\"version\"\s*\]", pyproject, re.M) is not None
        and 'attr = "nova_gui.__about__.__version__"' in pyproject
        and re.search(r'^version\s*=\s*"', pyproject, re.M) is None
    )
    add("版本单一真相源", single_source, f"__version__={pkg.__version__}")
    add("零第三方运行时依赖", re.search(r"^dependencies\s*=\s*\[\s*\]", pyproject, re.M) is not None)
    add("PySide6>=6.12.0 仅在 gui extra", "gui = [\"PySide6>=6.12.0\"]" in pyproject)

    # ---- AST 依赖方向 ----
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    bad_deps: list[str] = []
    for py in CDD.glob("*.py"):
        for mod in _imports(py):
            top = mod.split(".")[0]
            if top in ("nova_gui", "__future__") or top in stdlib:
                continue
            if top in _PHANTOM_DEPS:
                bad_deps.append(f"{py.name}:{mod}")
    add("cdd 不依赖 GUI / LLM / 其他范式（AST）", not bad_deps, "; ".join(bad_deps[:3]))

    # ---- 静态守卫 ----
    all_src = list(SRC.rglob("*.py")) + list((ROOT / "tests").glob("*.py"))
    token_hits: list[str] = []
    for py in all_src:
        text = py.read_text(encoding="utf-8")
        for token in _FORBIDDEN_TOKENS:
            if token in text:
                token_hits.append(f"{py.name}:{token}")
    add("无门控绕过开关", not token_hits, "; ".join(token_hits[:3]))

    audit_text = (CDD / "audit.py").read_text(encoding="utf-8")
    add(
        "render_value 缺失值返回「未知」",
        'return "未知" if value is None else str(value)' in audit_text,
    )

    # ---- 动态守卫 ----
    try:
        payload = json.loads(EXAMPLE_TABLE.read_text(encoding="utf-8"))
        table = cdd.parse_table(payload)
        report = cdd.validate_table(table)
        add("示例表 Schema 合法", report.ok, f"rate={report.decidable_rate:.2f}")
        instance = cdd.Instance(
            "I-0001",
            {
                "order.status": "paid",
                "help.available": True,
                "user.role": "edit",
                "order.total": 150000,
                "viewport.width": 1024,
                "locale": "zh-CN",
            },
        )
        records = cdd.drill_fallback(table, instance)
        add(
            "四级兜底演练 4/4",
            [r.actual_level.value for r in records] == ["L1", "L2", "L3", "L4"],
            ",".join(r.actual_level.value for r in records),
        )
        first = cdd.solve(table, instance, component_version="1.0.0").canonical_json()
        second = cdd.solve(table, instance, component_version="1.0.0").canonical_json()
        add("黄金用例逐字节可复现", first == second, f"len={len(first)}")
    except Exception as exc:  # pragma: no cover
        add("动态守卫可执行", False, repr(exc))

    acceptance = subprocess.run(
        [sys.executable, str(ACCEPTANCE), "--quiet"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    acceptance_lines = (acceptance.stdout or "").strip().splitlines()
    add(
        "生产级业务表逐表验收",
        acceptance.returncode == 0,
        acceptance_lines[-1] if acceptance_lines else acceptance.stderr.strip()[:120],
    )

    if not fast:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        tail = (proc.stdout or "").strip().splitlines()[-1:] or [""]
        add("pytest 全量", proc.returncode == 0, tail[0])
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="nova-gui 权威门禁")
    parser.add_argument("--fast", action="store_true", help="跳过 pytest（pre-commit 用）")
    args = parser.parse_args(argv)
    results: list[tuple[str, bool, str]] = _checks(args.fast)
    for name, ok, detail in results:
        mark = "OK  " if ok else "FAIL"
        suffix = f"  ({detail})" if detail else ""
        print(f"  [{mark}] {name}{suffix}")
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\nnova-gui check_all: {passed}/{total} {'ALL GREEN' if passed == total else 'FAILED'}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
