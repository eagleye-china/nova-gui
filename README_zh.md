# nova-gui 🌟

> **带确定性、零依赖 CDD 约束内核的 PySide6 桌面框架。**

[English](https://github.com/eagleye-china/nova-gui/blob/main/README.md) | **简体中文**

[![PyPI version](https://img.shields.io/pypi/v/nova-gui?color=blue&label=PyPI)](https://pypi.org/project/nova-gui/)
[![Python Version](https://img.shields.io/pypi/pyversions/nova-gui)](https://pypi.org/project/nova-gui/)
[![License](https://img.shields.io/badge/license-MIT-green)](https://github.com/eagleye-china/nova-gui/blob/main/LICENSE)
[![GitHub Stars](https://img.shields.io/github/stars/eagleye-china/nova-gui?style=social)](https://github.com/eagleye-china/nova-gui)

## 在四层范式中的位置

Nova 四层范式，每层各自可判定：

| 层 | 包 | 职责 |
| :-- | :-- | :-- |
|念头 | `nova-ndd` | 治理核心 · GATE-4 + WORM 审计链 |
|任务 | `nova-idd` | 研发期变更准入门禁 |
|**规则** | **`nova-gui`** | **CDD — 条件表 → 确定性布局树** |
|像素 | `pyside-orbit` | 运行时 QML 组件库 |

`nova-gui` 只负责**规则 → 布局**。`nova_gui.cdd` 内核纯标准库：不用 Qt、不用 LLM SDK、零第三方运行时依赖。
QML 窗口是可选的 `[gui]` extra，只渲染求解器结果，不参与决策。

## 🤔 为什么选择 nova-gui？

- 🚀 **零运行时依赖**：CI 无需 Qt、无需 LLM SDK 即可跑全套门禁。
- 📐 **规则先于像素**：条件表是唯一可验收交付物，求解器输出确定性布局树。
- 🛡️ **失败即阻断**：Schema、可判定性、四级兜底演练、状态归属审计全部 fail-closed。
- 🔁 **可复现**：规范化 JSON、黄金用例逐字节一致、生成物带零漂移锁。

## 📦 安装

```bash
pip install nova-gui                 # 仅 CDD 内核（零运行时依赖）
pip install "nova-gui[gui]"          # + PySide6 >= 6.12.0（QML 窗口）
```

## 🚀 快速开始（CLI）

```bash
python -m nova_gui.main \
  --table examples/cdd/order_table.json \
  --instance examples/cdd/order_instance.json \
  --drill --fail-on-unqualified

# 源文件直跑（无需包上下文 / PYTHONPATH）
python src/nova_gui/main.py --version
```

输出为单个 JSON，含 `schema` / `solve` / `verdict` / `drill`。退出码：`0` 通过、`1` 未达线（仅 `--fail-on-unqualified`）、`2` 契约错误。

## 🖥️ 快速开始（GUI）

```bash
pip install "nova-gui[gui]"
python -m nova_gui.main --gui \
  --table examples/cdd/order_table.json \
  --instance examples/cdd/order_instance.json
```

窗口直接渲染求解器给出的 `LayoutNode` 布局树、满足度、逐条条件判定、缺失值「未知」与四级兜底留痕。
工具栏可切换 L1–L4 对同一实例重算；`--gui-smoke-ms 250` 供 offscreen CI 启动后自动退出。
PySide6 只在 `--gui` 模式延迟导入，基础包保持零依赖。

## 🧾 生产级业务表逐表验收

```bash
python scripts/gen_production_tables.py --check   # 生成物零漂移锁
python scripts/acceptance.py                      # 5 张表 × 14 项阻断检查
python scripts/acceptance.py --gui                # 追加逐表 offscreen QML 绑定检查
```

样本集覆盖 order / inventory / approval / ticket / access 五个业务域，是**生产级验收样例**，不是客户生产数据。
报告落在 `output/nova-gui/production-acceptance/` 与 `output/nova-gui/production-acceptance-gui/`。
真实生产表只需按同一 Schema 放入 `examples/cdd/production/` 并在 manifest 登记，即可复用同一套门禁。
样本实测：可判定率 100%、满足度 0.95、边界覆盖率 90.0%、生成物漂移 0/16。

## 📋 条件表 Schema（要点）

一条条件是 `id` / `subject` / `operator` / `threshold` / `tier` / `weight`（另有可选 `context`、`layout_role`、`layout_visible`）。
权重之和必须为 `1.0`；未知键拒绝、主观词扫描（fail-closed）。
`M1` 在所有级别必守；`M2` 在非 L4 必守，L4 只保留 `M2_SURVIVAL`。
完整 Schema 与算分公式见法源 §3–§4。

## 🐍 Python API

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

## 🔍 门禁与证据

```bash
python scripts/check_all.py           # 38 项权威门禁，含全量 pytest
python scripts/probe_cdd_contract.py  # 法源校准的可复现实测
```

0.2.0/0.3.0 实测：pytest 37 passed · ruff 净 · mypy strict 14 文件净 ·
`check_all` 38/38 · `qmllint` 零告警 · wheel 20 条目（基础包零 `Requires-Dist`）。

唯一法源：[`docs/生成式UI-企业级旗舰版落地实施方案.md`](docs/生成式UI-企业级旗舰版落地实施方案.md)（V2.0）。
V1.0 原件逐字保留为史料，不回改。

## 🏷️ 版本说明

`0.1.0` 是初始骨架；当前版本 `0.3.0`。版本号由 `src/nova_gui/__about__.py` 经 `setuptools.dynamic`
单点提供（`pyproject.toml` 不再写静态 `version =`）。发布由维护者决策。

## 📜 开源协议

MIT License。

<p align="center"><sub>如果这个项目帮到你，欢迎 <a href="https://ifdian.net/a/eagleye168600">请我喝杯咖啡</a> ☕ —— 完全自愿，不设任何回报。</sub></p>
