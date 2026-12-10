# nova-gui 🌟

> **PySide6 desktop shell with a deterministic, zero-dependency CDD constraint kernel.**

**English** | [简体中文](https://github.com/eagleye-china/nova-gui/blob/main/README_zh.md)

[![PyPI version](https://img.shields.io/pypi/v/nova-gui?color=blue&label=PyPI)](https://pypi.org/project/nova-gui/)
[![Python Version](https://img.shields.io/pypi/pyversions/nova-gui)](https://pypi.org/project/nova-gui/)
[![License](https://img.shields.io/badge/license-MIT-green)](https://github.com/eagleye-china/nova-gui/blob/main/LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/eagleye-china/nova-gui?style=social)](https://github.com/eagleye-china/nova-gui)

## Where it fits

Nova's four-layer paradigm, each layer decidable on its own:

| Layer | Package | Role |
| :-- | :-- | :-- |
|念头 (volition) | `nova-ndd` | governance core · GATE-4 + WORM audit |
|任务 (task) | `nova-idd` | development-time admission gate |
|**规则 (rules)** | **`nova-gui`** | **CDD — conditions → deterministic layout** |
|像素 (pixels) | `pyside-orbit` | runtime QML components |

`nova-gui` owns only **rules → layout**. The `nova_gui.cdd` kernel is pure standard library: no Qt,
no LLM SDK, no third-party runtime dependency. The QML window is an optional `[gui]` extra, and
renders the solver's output rather than making decisions itself.

## Why nova-gui?

- 🚀 **Zero runtime dependencies**: CI can run the full gate without Qt or an LLM SDK.
- 📐 **Rules before pixels**: the condition table is the only verifiable artifact; the solver emits a deterministic layout tree.
- 🛡️ **Fail-closed gates**: schema, decidability, four-level fallback drills and state-ownership audits all block on violation.
- 🔁 **Reproducible**: canonical JSON, golden-case byte-for-byte identity, generated fixtures with a zero-drift lock.

## Install

```bash
pip install nova-gui                 # CDD kernel only (zero runtime dependencies)
pip install "nova-gui[gui]"          # + PySide6 >= 6.12.0 for the QML window
```

## Quick start (CLI)

```bash
python -m nova_gui.main \
  --table examples/cdd/order_table.json \
  --instance examples/cdd/order_instance.json \
  --drill --fail-on-unqualified

# direct script mode (no package context / PYTHONPATH needed)
python src/nova_gui/main.py --version
```

Output is one JSON document with `schema`, `solve`, `verdict` and (optionally) `drill`.
Exit codes: `0` = pass, `1` = below threshold (only with `--fail-on-unqualified`), `2` = contract error.

## Quick start (GUI)

```bash
pip install "nova-gui[gui]"
python -m nova_gui.main --gui \
  --table examples/cdd/order_table.json \
  --instance examples/cdd/order_instance.json
```

The window renders the solver's `LayoutNode` tree, verdict, condition decisions, missing values as `未知`, and the four-level drill trace.
Switch L1–L4 in the toolbar to recompute the same instance; `--gui-smoke-ms 250` runs an offscreen smoke test and exits.
PySide6 is imported lazily only in `--gui` mode — the base package stays dependency-free.

## Production table acceptance

```bash
python scripts/gen_production_tables.py --check   # generated fixtures unchanged (drift lock)
python scripts/acceptance.py                      # 5 tables × 14 blocking checks
python scripts/acceptance.py --gui                # + offscreen QML binding per table
```

Five production-grade business samples (order / inventory / approval / ticket / access) are **generated fixtures, not customer production data**.
Reports are written to `output/nova-gui/production-acceptance/` and `output/nova-gui/production-acceptance-gui/`.
To accept real production tables, add them to `examples/cdd/production/manifest.json` and rerun the same commands.
Measured on the fixtures: decidability 100%, score 0.95, boundary coverage 90.0%, drift 0/16.

## Condition table schema (essentials)

A condition is `id` / `subject` / `operator` / `threshold` / `tier` / `weight` (plus optional `context`, `layout_role`, `layout_visible`).
Weights must sum to `1.0`; unknown keys are rejected and subjective wording is scanned (fail-closed).
`M1` must hold in every level; `M2` holds except at `L4`, where only `M2_SURVIVAL` survives.
The full schema and scoring formula are in the law document (§3–§4).

## Python API

```python
import json
from nova_gui.cdd import Instance, compute_score, parse_table, solve, validate_table

with open("examples/cdd/order_table.json", encoding="utf-8") as fh:
    table = parse_table(json.load(fh))
report = validate_table(table)
assert report.ok, report.issues

with open("examples/cdd/order_instance.json", encoding="utf-8") as fh:
    instance = Instance(**json.load(fh))
result = solve(table, instance)
verdict = compute_score(table, result, instance, threshold=0.85)
print(verdict.score, verdict.qualified)   # 0.95 True
```

## Verification

```bash
python scripts/check_all.py           # 38 authority gates, includes full pytest
python scripts/probe_cdd_contract.py  # reproducible evidence for the law document
```

Measured for 0.2.0/0.3.0: pytest 37 passed · ruff clean · mypy strict 14 files clean ·
`check_all` 38/38 · `qmllint` zero warnings · wheel 20 entries (no unconditional `Requires-Dist`).

The governing law is [`docs/生成式UI-企业级旗舰版落地实施方案.md`](docs/生成式UI-企业级旗舰版落地实施方案.md) (V2.0).
The V1.0 document is retained verbatim as history and is never edited.

## Version note

`0.1.0` was the initial scaffold. `0.3.0` is the current version; the version is derived from
`src/nova_gui/__about__.py` via `setuptools.dynamic` (single source of truth — no static
`version =` in `pyproject.toml`). Publishing is a decision made by the maintainer.

## License

MIT License. See [LICENSE](https://github.com/eagleye-china/nova-gui/blob/main/LICENSE).

<p align="center"><sub>If this project helps you, you can <a href="https://ifdian.net/a/eagleye168600">buy me a coffee</a> ☕ — entirely optional, no strings attached.</sub></p>
