"""
nova-gui CLI：从条件表 + 实例 JSON 求解并算分。

法源：`docs/生成式UI-企业级旗舰版落地实施方案.md` §6。
本入口不依赖 Qt；GUI 渲染层通过 ``LayoutNode.to_json_dict()`` 消费输出。

pip install "nova-gui[gui]"
python -m nova_gui.main --gui \
  --table examples/cdd/order_table.json \
  --instance examples/cdd/order_instance.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# 两种运行方式都要可用：
#   1) python -m nova_gui.main ...          （有包上下文，直接绝对导入）
#   2) python <path>/src/nova_gui/main.py  （无包上下文，先注入 src 再绝对导入）
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nova_gui.__about__ import __version__  # noqa: E402
from nova_gui.cdd import (  # noqa: E402
    Instance,
    compute_score,
    drill_fallback,
    parse_table,
    solve,
    validate_table,
)
from nova_gui.cdd.errors import CDDError, SchemaError  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TABLE = ROOT / "examples" / "cdd" / "order_table.json"
DEFAULT_INSTANCE = ROOT / "examples" / "cdd" / "order_instance.json"


def _load_json(path: str) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SchemaError(f"{path}: 顶层必须是 JSON 对象")
    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nova-gui", description="CDD 约束求解与验收算分")
    parser.add_argument("--version", action="version", version=f"nova-gui {__version__}")
    parser.add_argument("--table", help="条件表 JSON 路径（GUI 模式可省略，默认黄金用例）")
    parser.add_argument("--instance", help="实例 JSON 路径（GUI 模式可省略，默认黄金用例）")
    parser.add_argument("--gui", action="store_true", help="启动 QML 渲染层（需 nova-gui[gui]）")
    parser.add_argument(
        "--gui-smoke-ms",
        type=int,
        default=0,
        help="GUI 模式下定时退出毫秒数；>0 供 offscreen CI 冒烟",
    )
    parser.add_argument("--component-version", default="1.0.0")
    parser.add_argument("--threshold", type=float, default=0.85)
    parser.add_argument("--drill", action="store_true", help="附带四级兜底演练记录")
    parser.add_argument(
        "--fail-on-unqualified",
        action="store_true",
        help="不满足达标线时退出码 1（CI 用）",
    )
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.gui:
        try:
            from nova_gui.gui.app import GuiBootError, launch_gui
        except ImportError as exc:
            print(
                json.dumps(
                    {"error": f"GUI 模式需安装 nova-gui[gui]：{exc}"},
                    ensure_ascii=False,
                ),
                file=sys.stderr,
            )
            return 2
        try:
            return launch_gui(
                args.table or str(DEFAULT_TABLE),
                args.instance or str(DEFAULT_INSTANCE),
                component_version=args.component_version,
                threshold=args.threshold,
                smoke_ms=args.gui_smoke_ms,
            )
        except (GuiBootError, CDDError, OSError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
            return 2

    if not args.table or not args.instance:
        print(
            json.dumps(
                {"error": "CLI 模式必须同时提供 --table 与 --instance；GUI 模式加 --gui"},
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 2

    try:
        table = parse_table(_load_json(args.table))
        report = validate_table(table)
        if not report.ok:
            raise SchemaError("; ".join(report.issues))
        raw_instance = _load_json(args.instance)
        instance = Instance(
            instance_id=str(raw_instance.get("instance_id", "I-0001")),
            values=dict(raw_instance.get("values", {})),
            context=str(raw_instance.get("context", "any")),
            dims=dict(raw_instance.get("dims", {})),
        )
        result = solve(table, instance, component_version=args.component_version)
        verdict = compute_score(table, result, instance, threshold=args.threshold)
        output: dict[str, Any] = {
            "schema": report.to_json_dict(),
            "solve": result.to_json_dict(),
            "verdict": verdict.to_json_dict(),
        }
        if args.drill:
            output["drill"] = [r.to_json_dict() for r in drill_fallback(table, instance)]
    except (CDDError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2

    print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
    return 1 if args.fail_on_unqualified and not verdict.qualified else 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(run())
