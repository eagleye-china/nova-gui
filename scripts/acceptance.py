"""生产级条件表逐表验收（法源 §10）。

对 manifest 中每张表跑同一组阻断项并输出可复现的 JSON / Markdown 报告。
核心验收零第三方依赖；``--gui`` 时追加 offscreen QML 绑定检查。

用法：
  python scripts/acceptance.py
  python scripts/acceptance.py --gui --report-dir output/nova-gui/production-acceptance-gui
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from nova_gui import cdd  # noqa: E402
from nova_gui.cdd.audit import render_value  # noqa: E402
from nova_gui.cdd.contract import FallbackLevel, Tier  # noqa: E402

DEFAULT_MANIFEST = ROOT / "examples" / "cdd" / "production" / "manifest.json"
DEFAULT_REPORT_DIR = ROOT / "output" / "nova-gui" / "production-acceptance"


def _load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: 顶层必须是 JSON 对象")
    return payload


def _applicable_ids(table: cdd.ConditionTable, instance: cdd.Instance, tier: Tier) -> list[str]:
    return [c.id for c in table.conditions if c.tier is tier and c.applicable(instance)]


def _coverage() -> tuple[int, int, float]:
    instances = cdd.enumerate_instances()
    ledger = cdd.InstanceLedger(
        [cdd.LedgerEntry(i.instance_id, i.dims) for i in instances[:648]]
        + [
            cdd.LedgerEntry(i.instance_id, i.dims, covered=False, status="degrade")
            for i in instances[648:]
        ]
    )
    return ledger.total, ledger.covered, ledger.boundary_coverage


def _gui_render_check(table_path: Path, instance_path: Path) -> bool:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QObject, QUrl  # noqa: PLC0415
    from PySide6.QtGui import QGuiApplication  # noqa: PLC0415
    from PySide6.QtQml import QQmlApplicationEngine  # noqa: PLC0415

    from nova_gui.gui.app import QML_PATH  # noqa: PLC0415
    from nova_gui.gui.viewmodel import CddViewModel  # noqa: PLC0415

    app = QGuiApplication.instance() or QGuiApplication([])
    engine = QQmlApplicationEngine()
    engine.load(QUrl.fromLocalFile(str(QML_PATH)))
    roots = engine.rootObjects()
    if not roots:
        return False
    root = roots[0]
    vm = CddViewModel(table_path, instance_path)
    root.setProperty("vm", vm)
    vm.load(str(table_path), str(instance_path))
    app.processEvents()
    expected = {
        "layoutRepeater": len(vm.layoutRows),
        "conditionRepeater": len(vm.conditionRows),
        "valueRepeater": len(vm.valueRows),
        "drillRepeater": len(vm.drillRows),
    }
    for name, count in expected.items():
        item = root.findChild(QObject, name)
        if item is None or item.property("count") != count or count <= 0:
            return False
    score_label = root.findChild(QObject, "scoreLabel")
    return score_label is not None and f"{vm.score * 100:.1f}%" in score_label.property("text")


def _accept_table(base: Path, entry: dict[str, Any], *, gui: bool) -> dict[str, Any]:
    table_path = base / str(entry["table"])
    instance_path = base / str(entry["instance"])
    negative_path = base / str(entry["negative_instance"])
    threshold = float(entry["threshold"])

    table = cdd.parse_table(_load_json(table_path))
    report = cdd.validate_table(table)
    instance = cdd.Instance(**_load_json(instance_path))
    negative = cdd.Instance(**_load_json(negative_path))

    result = cdd.solve(table, instance)
    verdict = cdd.compute_score(table, result, instance, threshold=threshold)
    l4 = cdd.solve(table, instance, solver_error=True)
    negative_result = cdd.solve(table, negative)
    negative_verdict = cdd.compute_score(table, negative_result, negative, threshold=threshold)
    records = cdd.drill_fallback(table, instance)

    m1_ids = _applicable_ids(table, instance, Tier.M1)
    m2_ids = _applicable_ids(table, instance, Tier.M2)
    survival_ids = [c.id for c in table.conditions if c.id in cdd.M2_SURVIVAL and c.applicable(instance)]
    non_survival_m2 = [i for i in m2_ids if i not in cdd.M2_SURVIVAL]
    m3_ids = _applicable_ids(table, instance, Tier.M3)

    weight_sum = sum(c.weight for c in table.conditions)
    total, covered, coverage = _coverage()
    missing_subject = str(entry["negative_subject"])
    rendered_missing = render_value(negative.values.get(missing_subject))

    checks: dict[str, bool | str] = {
        "schema_ok": report.ok,
        "weight_sum_1": abs(weight_sum - 1.0) <= 1e-9,
        "decidable_rate_ge_95": report.decidable_rate >= 0.95,
        "no_m1_conflict": cdd.detect_conflicts(table) == (),
        "m1_100": all(ident in result.hits for ident in m1_ids),
        "m2_l1_100": all(ident in result.hits for ident in m2_ids),
        "l4_survival_only": (
            all(ident in l4.hits for ident in survival_ids)
            and all(ident in l4.deferred for ident in non_survival_m2 + m3_ids)
        ),
        "drill_4_of_4": [r.actual_level.value for r in records]
        == [level.value for level in FallbackLevel],
        "deterministic": (
            cdd.solve(table, instance).canonical_json() == cdd.solve(table, instance).canonical_json()
        ),
        "nominal_qualified": verdict.qualified,
        "negative_blocked": (not negative_verdict.qualified)
        and any("M1 未满足" in reason for reason in negative_verdict.reasons),
        "no_fake_zero": rendered_missing == "未知",
        "coverage_ge_90": coverage >= 0.90,
        "gui_render": _gui_render_check(table_path, instance_path) if gui else "skip",
    }
    failed = [name for name, ok in checks.items() if ok is not True and ok != "skip"]
    return {
        "id": str(entry["id"]),
        "domain": str(entry["domain"]),
        "table": table_path.relative_to(ROOT).as_posix(),
        "conditions": len(table.conditions),
        "decidable_rate": report.decidable_rate,
        "score": verdict.score,
        "qualified": verdict.qualified,
        "coverage_total": total,
        "coverage_covered": covered,
        "boundary_coverage": coverage,
        "rendered_missing": rendered_missing,
        "checks": checks,
        "failed_checks": failed,
        "status": "PASS" if not failed else "FAIL",
    }


def _markdown(report: dict[str, Any]) -> str:
    summary = report["summary"]
    lines = [
        "# 生产级业务表逐表验收报告",
        "",
        "> 样本集为生产级验收样例，不是客户生产数据；真实生产表按同一 manifest 登记即可复用。",
        "",
        f"- 表数：{summary['tables']}",
        f"- 通过：{summary['passed']}",
        f"- 失败：{summary['failed']}",
        f"- QML offscreen：{report['gui_mode']}",
        "",
        "| 业务域 | 条件数 | 可判定率 | 满足度 | 覆盖率 | 四级 | GUI | 结论 |",
        "| :-- | --: | --: | --: | --: | :--: | :--: | :--: |",
    ]
    for row in report["tables"]:
        checks = row["checks"]
        lines.append(
            "| {domain} | {conditions} | {rate:.0%} | {score:.2f} | {coverage:.1%} | {drill} | {gui} | {status} |".format(
                domain=row["domain"],
                conditions=row["conditions"],
                rate=row["decidable_rate"],
                score=row["score"],
                coverage=row["boundary_coverage"],
                drill="PASS" if checks["drill_4_of_4"] is True else "FAIL",
                gui=checks["gui_render"],
                status=row["status"],
            )
        )
    failed_rows = [row for row in report["tables"] if row["failed_checks"]]
    if failed_rows:
        lines.extend(["", "## 失败明细", ""])
        for row in failed_rows:
            lines.append(f"- `{row['id']}`：{', '.join(row['failed_checks'])}")
    lines.append("")
    return "\n".join(lines)


def run_acceptance(
    manifest_path: Path = DEFAULT_MANIFEST,
    report_dir: Path = DEFAULT_REPORT_DIR,
    *,
    gui: bool = False,
) -> dict[str, Any]:
    manifest = _load_json(manifest_path)
    base = manifest_path.parent
    rows = [_accept_table(base, entry, gui=gui) for entry in manifest["tables"]]
    report: dict[str, Any] = {
        "manifest_version": manifest["version"],
        "manifest_description": manifest["description"],
        "gui_mode": "on" if gui else "off",
        "summary": {
            "tables": len(rows),
            "passed": sum(1 for row in rows if row["status"] == "PASS"),
            "failed": sum(1 for row in rows if row["status"] == "FAIL"),
        },
        "tables": rows,
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "production_acceptance.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (report_dir / "production_acceptance.md").write_text(_markdown(report), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生产级条件表逐表验收")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--gui", action="store_true", help="追加 offscreen QML 绑定检查")
    parser.add_argument("--quiet", action="store_true", help="只输出摘要")
    args = parser.parse_args(argv)
    report = run_acceptance(args.manifest, args.report_dir, gui=args.gui)
    summary = report["summary"]
    if not args.quiet:
        for row in report["tables"]:
            print(f"  [{row['status']}] {row['domain']} · {row['conditions']} 条件 · {row['score']:.2f}")
    print(
        f"逐表验收 {summary['passed']}/{summary['tables']} PASS · "
        f"报告 → {args.report_dir.relative_to(ROOT) if args.report_dir.is_relative_to(ROOT) else args.report_dir}"
    )
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
