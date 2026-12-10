# Changelog
所有版本变更记录，遵循 [Semantic Versioning](https://semver.org/) 规范。**置顶最新，史料不回改。**

## [0.3.0] - 2026-12-10

### ✨ 门面文档完善
- README.md / README_zh.md 双语对齐并完善：补四层范式定位（NDD→IDD→CDD→渲染）、源文件直跑入口、
  生产级验收的真实边界声明、Python API 的字段签名校准、验证命令与法源链指引。
- 版本由 `0.2.0` 升 `0.3.0`（CSA 明示统一升版；dynamic 单点真相源 `nova_gui.__about__.py`，pyproject 静态 version 缺席）。
- 本段仅升版 + 门面文档；功能与判据沿用 0.2.0 段（pytest 37 / check_all 38/38 / 逐表 5/5），不重复宣称。
- **零 commit / push / tag / PyPI**（由 CSA 分别发布）。

## [0.2.0] - 2026-12-10
### ✨ Features
- **首次真实实现 CDD 内核**：`nova_gui.cdd` 八模块（contract / validate / solver / score / audit / ledger / errors / `__init__`），纯标准库、零第三方运行时依赖。
- 条件表 fail-closed Schema（未知键拒绝、权重归一 = 1、主观词扫描）、确定性求解与 M1 冲突检测、布局树规范化 JSON。
- 四级兜底自动演练（L1–L4 四件套）、约束满足度算分（让步量 0 分母定义、扣分封顶、算前定标）、实例台账与 720 维覆盖率、状态越界与假零值守卫。
- 空壳 `main.py` 退场，改为可运行 CLI（`--table` / `--instance` / `--drill` / `--fail-on-unqualified`）；示例条件表与实例落盘。
- **GUI 渲染适配落地**：`nova_gui/gui/{viewmodel,app}.py` + `qml/main.qml` 把 `LayoutNode`、逐条条件判定、满足度、输入值（缺失→「未知」）与四级留痕渲染为自适应窗口；工具栏切换 L1–L4 对同一实例重算。
- `main.py` 增 `--gui` / `--gui-smoke-ms`；PySide6 只在 GUI 模式延迟导入，基础包仍零运行时依赖。
- **生产级业务表逐表验收**：`scripts/gen_production_tables.py` 生成 5 业务域 × (表/正例/负例) + manifest 共 16 个生成物；`scripts/acceptance.py` 对每表跑 14 项阻断检查并可选 `--gui` 追加 offscreen QML 绑定，产出核心/GUI 两份 Markdown+JSON 报告。样本为生产级验收样例，不是客户生产数据。
- `scripts/check_all.py` 权威门禁 **38/38**（法源 G1–G3 / S1–S6 / M1–M3 / L1–L4 / C1–C8 ↔ 代码锚点、AST 依赖、史料哈希、S5 渲染链、生成物零漂移、逐表验收、动态演练、pytest）；`scripts/probe_cdd_contract.py` 可复现实测。
- 法源 V2.0 落盘；V1.0 原件逐字保留（哈希 `28c1e1a7…`）。
### 🐛 Fixed
- `main.py` 支持源文件绝对路径直跑：无包上下文时先注入 `src` 到 `sys.path`，再绝对导入；`python -m nova_gui.main` 与 `python <path>/main.py` 两种入口均有回归测试。
- V1.0 史料文件一度从磁盘消失，按已记录 SHA-256 从会话原文逐字重建（29257 字节 / 638 行 / 哈希 `28c1e1a7…`），门禁史料锁继续有效。
- GUI 视图模型初版有 `_condition_rows` 属性/方法同名导致 `TypeError`，已改名 `_build_condition_rows` 并加 offscreen 启动回归。
- QML 初版存在 72 处未限定访问告警，已改为显式 `root.vm` 与 `required property model`；`qmllint` 零告警。
### ⚠️ Changed
- `pyproject.toml` 改 `dynamic = ["version"]`，版本唯一真相源 `nova_gui.__about__.py`（0.2.0）；运行时依赖清空，PySide6 移到 `[gui]` extra（地板 `>=6.12.0`）。wheel 内 `__about__` 与 METADATA 均为 0.2.0。
### ✅ 判据
- pytest **37 passed** · ruff 净 · mypy strict **14 文件净** · check_all **38/38** · qmllint 零告警 · CLI 退出码 0/1/2 全路径实测（含源文件直跑）。
- GUI offscreen：模块与源文件两种 `--gui` 入口均 0 退出；根窗口 repeater 计数 8/7/6/4，L1→L4 满足度文本 95.0%→80.0%；wheel 20 条目、双处版本 0.2.0、基础包零无条件依赖。
- 逐表验收：**5/5 PASS**（核心 + GUI），14 项检查全通过，可判定率 100%、满足度 0.95、覆盖率 90.0%、生成物漂移 0/16；报告在 `output/nova-gui/production-acceptance{,-gui}/`。
- **零 commit / push / tag / PyPI**（发布须 CSA 明示）。

## [0.1.0] - 2026-12-08
### ✨ Features
- 初始版本发布，搭建完整的企业级工程骨架。
- 完成 PyPI 和 GitHub 的发版流水线配置。
