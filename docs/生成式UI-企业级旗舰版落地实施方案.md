# 《生成式 UI》企业级旗舰版落地实施方案（V2.0 终极版）

> **文档身份**：本文件是 nova-gui 的唯一研发法源（V2.0）。`生成式UI-企业级旗舰版最终落地实施方案.md`（V1.0）逐字保留为史料，禁止回改；本文件与 V1.0 冲突之处，**一律以本文件为准**。
>
> **版本**：V2.0.0　**生效**：2026-12-10　**Owner**：Nova 架构委员会（AI 协同架构师：小诺）
> **适用范围**：nova-gui 运行时门禁、CDD 条件工程、PySide6 渲染层、CI/CD 与合规
> **史料哈希**：V1.0 `28c1e1a7c9c56af29107cc9a0ecd2c59460522b6e21bb496e3f042bb3f042a63`

---

## 0. 本版为什么存在：实测校准（V1.0 → V2.0）

V1.0 是一份结构完整的“计划稿”，但对 nova-gui 仓库做了**失实陈述**：仓库当时只有空壳入口（`main.py` 两行注释、模板 QML）、`pyproject.toml` 停留 `PySide6>=6.6` 且带 `openai` 运行时依赖、`git log` 零提交。本版按“账实必校准”改为**首次交付法源**，先给可运行实现，再谈路线图。

| 编号 | V1.0 说法 | 本机实测 / 本版裁决 |
| :-- | :-- | :-- |
| **C1** | “六段引擎”已可落地 | V1.0 只列 S1–S6 职责，零代码；V2.0 把 S1–S6 收敛为 `nova_gui.cdd` 五个真实模块，S6 由 `scripts/check_all.py` + `tests/` 承担 |
| **C2** | 四级兜底“必守条件 100%” | 概念自相矛盾；V2.0 明确 **M1 永远 100%、M2 到 L4 只保命操作、M3 允许显式降级**，且“必守保全率”只统计 M1+M2 |
| **C3** | 满足度 `B = Σ(w_i×hit_i)/Σ(w_i)`，扣分 `P = min(1, ...)` | 若 `Σw_i < 1`（权重只登记部分条件），`B` 会被放大；V2.0 强制 **权重归一 = 1，否则 Schema 阻断**，并改扣分封顶为可调 `penalty_cap ≤ 1`，`S = max(0, B−P)` |
| **C4** | 让步量“按权重口径” | 未定义“可选条件集合”如何取证；V2.0 用 `Condition.tier ∈ {optional}` 精确圈定分母，零可选条件时让步量定义 **0.0** 而非 0/0 |
| **C5** | “M1/M2 未满足直接不合格” | 未定义 M2 在 L4 的部分达成；V2.0 定义 `M2_SURVIVAL` 显式白名单，L4 只对该集合计数 |
| **C6** | 条件 DSL 是 YAML | 运行时零第三方依赖；V2.0 用**受限 JSON**（UTF-8、禁用注释与锚点），YAML 只作文档示意，不进运行时 |
| **C7** | `openai` 在运行时依赖里 | LLM 翻译属 Phase 4 可选能力，不得进基础依赖；V2.0 基础包 `dependencies=[]`，`[gui]` extra 才带 PySide6>=6.12.0 |
| **C8** | “可判定率 ≥95% / 边界覆盖率 ≥90%” | V1.0 未给不可判定时的退出码；V2.0 门禁对可判定率、Schema、权重归一做**阻断**，覆盖率未达标**告警但可放行** |

**本版不承诺**：像素级还原、AI 直接出最终界面、废弃设计稿、跨业务域无条件复用、LLM 写条件后跳过可判定性校验。

---

## 1. 范式定位与边界（法源链不悬空）

### 1.1 四层分工

| 层 | 范式 | 输入 | 输出 | 回答的问题 | 仓 |
| :-- | :-- | :-- | :-- | :-- | :-- |
| L0 认知层 | NDD 意念驱动 | 未言明的决断 | `IntentVector` | 人到底想要什么 | `nova-ndd` |
| L1 意图层 | IDD 意图驱动 | 说出口的意图 | 结构化任务/指令 | 要做什么 | `nova-idd` |
| **L2 约束层** | **CDD 约束驱动** | **可验条件表** | **合法布局树** | **在什么条件下长成什么样** | **`nova-gui.cdd`** |
| L3 渲染层 | 生成式 UI | 布局树 + 组件库 | 可运行界面 | 最终呈现 | `nova-gui` + QML |

四层**单向依赖**：L2 不 import NDD/IDD，不读取其对象；需要上层输入时由适配层在仓外把 `IntentVector` / 意图文档**投影**为条件表。禁止把治理字段（risk / decision / audit）塞进 `Condition` —— 与 NDD V3.0 的“治理字段结构性剥离”同构。

### 1.2 三条不可协商的铁律

- **G1 规则先于像素**：没有条件表的界面不得进入验收，设计稿降级为参考。
- **G2 状态不越界**：权威来源只读、派生状态可重算、界面局部态可弃；取不到值必须渲染“未知/不可用”，禁止假零值。
- **G3 降级必须留痕**：L2/L3/L4 的每一次让步都要在台账里写明触发信号、实际级别、放弃条件，禁止静默降级。

### 1.3 与 V1.0 的层级关系

V1.0 §1.3 的四层表保留，但新增约束：**CDD 只做“合法性”判定，不做“价值观”裁决**。必守条件互斥时抛 `ConstraintConflict`，由人裁决并回写条件表，引擎不得用特例补丁自行消解。

---

## 2. 条件工程：S1/S2 的可判定实现

### 2.1 条件对象（受限 JSON）

一个条件必须包含下列字段；任何多余字段由 Schema 拒绝（fail-closed，与 IDD front-matter 同口径）：

| 字段 | 类型 | 约束 |
| :-- | :-- | :-- |
| `id` | str | `^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*(?:-\d{3})?$`；必守生存条件可用语义短 ID（`C-EXIT`），其余建议带三位序号（`C-ORDER-001`） |
| `desc` | str | 非空，禁止 V1.0 列出的主观词表 |
| `tier` | enum | `M1` / `M2` / `M3` / `optional` |
| `subject` | str | 数据字段路径，`^[a-zA-Z_][\w.]*$` |
| `operator` | enum | `eq` `neq` `gt` `gte` `lt` `lte` `in` `exists` |
| `threshold` | JSON | `in` 必须是非空数组；其余禁止 dict/list |
| `context` | str | `any` 或 `key=value` 形式 |
| `weight` | float | `0 < w ≤ 1`，**同表合计必须 = 1.0**（容差 1e-9） |
| `source` | str | 只读数据源路径，非空 |
| `fallback` | enum | `L1` / `L2` / `L3` / `L4` |
| `owner` | str | 非空 |
| `version` | str | 语义化版本 `X.Y.Z` |

顶层条件表：`{"version": "1.0.0", "domain": "order", "conditions": [...]}`；禁止额外顶层键。

### 2.2 可判定性扫描（`validate_table`）

阻断级规则：

1. 字段缺失/类型不符/多余键；ID 重复；
2. 主观词命中（`美观` `大气` `清爽` `醒目` `较快` `适当` `一般` `尽量` `合理`）；
3. 权重合计 ≠ 1 或越界；`in` 的操作数不是数组；`context` 非法；
4. 条件自相矛盾：同一 `id` 出现两次、同一个 `desc` 绑定两个不同 `tier`。

输出 `ValidationReport(issues, decidable_rate)`；`decidable_rate = 可判定条件数 / 总数`，低于阈值（默认 0.95）由门禁阻断。

### 2.3 M1/M2/M3 与兜底阶梯（修正 C2/C5）

| 级别 | 触发信号 | M1 | M2 | M3 | 禁止事项 |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **L1 完整解** | 全条件满足 | 100% | 100% | 100% | — |
| **L2 部分满足** | 非核心数据超时 | 100% | 100% | 显式标注未满足 | 静默隐藏 |
| **L3 必守兜底** | 核心数据源断连（健康失败 ≥2 次） | 100% | 100% | 占位 | 填假数据 |
| **L4 静态安全面** | 求解异常/白屏 | 100% | 仅 `M2_SURVIVAL` 白名单 | 缺失 | 自动重试风暴、白屏无提示 |

`M2_SURVIVAL = frozenset({"C-EXIT", "C-HELP", "C-READONLY-CORE"})`：L4 只对白名单内的 M2 条件计数，其余 M2 在 L4 明确记为 `deferred`，不算违反 M1/M2 保全率。

---

## 3. 求解器：S3/S4/S5 的确定性实现

### 3.1 求值语义

- 条件对 `Instance` 求值，命中记 1，未命中记 0；`exists` 用 key 是否存在且值非 `None` 判定；
- `context` 不是 `any` 时必须等于实例的 `context` 字符串，否则该条件**不适用**（既不 hit 也不计入分母）；
- 布局树由 `LayoutNode(role, visible, enabled, children)` 组成；每个条件可带可选的 `layout_role` 控制节点可见性；
- 排序稳定：按 `(tier_order, -weight, id)` 排序，禁止依赖字典遍历顺序、随机种子或系统时间。

### 3.2 冲突检测

同一实例的 M1 条件中，若两个条件的 `layout_role` 相同而期望可见性互斥（由 `layout_visible` 字段声明），抛 `ConstraintConflict`；求解器**不自动修复**，要求人工裁决后升条件表版本重跑。

### 3.3 确定性与可复现

`SolveRequest(table_version, instance, component_version)` 三元组相同，布局树规范化 JSON 必须逐字节相同。门禁以黄金用例比对；禁止依赖 `hash()` 迭代顺序。

### 3.4 性能预算

单实例 ≤ 50ms（P95）、千级实例 ≤ 5s、冲突检测 ≤ 10ms、布局树下发 ≤ 20ms。V2.0 首次交付以**纯 Python 线性扫描**达成小样本预算；千级批量与多目标 ILP 属后续阶段，不得在方案里宣称已达标。

---

## 4. 验收：S6 的算分与台账（修正 C3/C4）

### 4.1 实例台账

`InstanceLedger` 记录 `instance_id`、维度组合、期望/实际、状态（`pass` / `degrade` / `fail`）、`deferred` 条件列表。维度穷举 = 数据态 × 视口 × 权限 × 语言 × 主题；`boundary_coverage = covered / total`，零实例定义为 0.0。

### 4.2 满足度公式

前置条件：**M1 全部命中**；M2 在非 L4 级别必须全部命中，L4 只检查 `M2_SURVIVAL`。否则返回 `Verdict(score=0, qualified=False)`。

```text
eligible   = 适用条件集合（context 匹配）
B          = Σ(w_i × hit_i) / Σ(w_i)          # 权重已归一；分母仅含适用条件
concession = Σ(w_i for tier==optional and not hit) / Σ(w_i for tier==optional)
P          = min(penalty_cap, 0.05×冲突数 + 0.02×越界写入数 + 0.01×积压待决项)
S          = max(0, B − P)
```

- `concession` 分母为 0 时定义 **0.0**（修正 C4）；
- `penalty_cap` 默认 1.0，可在算分前版本化配置；达标线同样**算前定标**，算后改线由反向锁拦截；
- 输出 `Verdict` 必须携带 `score` / `qualified` / `concession` / `deduction` / `degraded` 与扣分明细。

### 4.3 算分示例

| 项 | 数值 |
| :-- | :-- |
| 命中权重合计（适用条件内） | 0.86 |
| 可选条件未命中权重 / 可选总权重 | 0.10 |
| 冲突数 / 越界写入数 / 积压待决 | 2 / 1 / 3 |

```text
B = 0.86
concession = 0.10
P = 0.05×2 + 0.02×1 + 0.01×3 = 0.15
S = max(0, 0.86 − 0.15) = 0.71   # 达标线 0.85 → 不合格
```

### 4.4 四级兜底自动演练

`drill_fallback()` 对 L1–L4 逐个注入故障，产出四件套（触发信号 → 实际级别 → 文本快照 → 台账记录）。**未演练的级别视同不存在**；`check_all` 要求四级全部覆盖，缺级阻断。

---

## 5. 状态分层与红线（G2 的机器化）

| 层 | 权限 | 守卫 |
| :-- | :-- | :-- |
| 权威来源 | 只读 | `StateAudit.assert_no_illegal_write()` 比对 `ownership` 声明 |
| 派生状态 | 只读且可重算 | 不得缓存后不回源（静态扫描 `cache_derived` 禁用） |
| 界面局部态 | 可写可弃 | 不得持久化到权威路径 |

`NO_FAKE_ZERO`：值缺失时 `render_value(None)` 返回 `"未知"`，不得是 `0` / `""` / `"--"`。测试用反向锁断言 `render_value(None) != "0"`。

---

## 6. 工程落地清单（本版已实现）

| 组件 | 路径 | 职责 |
| :-- | :-- | :-- |
| 条件数据契约 | `src/nova_gui/cdd/contract.py` | `Condition` `ConditionTable` `Instance` `LayoutNode` `Severity` |
| 校验器 | `src/nova_gui/cdd/validate.py` | Schema / 主观词 / 权重归一 / 可判定率 |
| 求解器 | `src/nova_gui/cdd/solver.py` | 确定性求值、冲突检测、布局树、四级兜底 |
| 验收算分 | `src/nova_gui/cdd/score.py` | `Verdict` / 让步量 / 扣分 / 达标线 |
| 状态审计 | `src/nova_gui/cdd/audit.py` | 越界写入与假零值守卫 |
| 实例台账 | `src/nova_gui/cdd/ledger.py` | 维度穷举、覆盖率、四件套记录 |
| 权威门禁 | `scripts/check_all.py` | 法源 ↔ 代码锚点、AST 依赖、pytest 全量 |
| 证据脚本 | `scripts/probe_cdd_contract.py` | 可复现实测输出 |
| CLI 入口 | `src/nova_gui/main.py` | 条件表 + 实例 → JSON 求解 / 算分 / 四级演练；`--gui` 延迟进渲染层 |
| GUI 视图模型 | `src/nova_gui/gui/viewmodel.py` | `LayoutNode` → 行数据、条件判定、缺失值「未知」、L1–L4 重算 |
| QML 渲染层 | `src/nova_gui/qml/main.qml` | 满足度 / 布局树 / 条件 / 输入值 / 四级留痕，自适应两栏 |
| 生产级表生成器 | `scripts/gen_production_tables.py` | 5 业务域 × (表/正例/负例) + manifest，共 16 个生成物，带 `--check` 漂移锁 |
| 逐表验收器 | `scripts/acceptance.py` | 14 项阻断检查 + 可选 `--gui` offscreen 绑定检查，产出 JSON/Markdown 报告 |
| 黄金用例输入 | `examples/cdd/order_table.json` / `order_instance.json` | 7 条条件、权重合计 1.0、720 维台账的对照样本 |
| 生产级验收样本 | `examples/cdd/production/` | order / inventory / approval / ticket / access 五张 8 条件表，非客户生产数据 |

**本轮实测判据**：pytest **37 passed** · ruff 净 · mypy strict **14 文件净** · `check_all` **38/38** · `qmllint` 零告警 · offscreen 根窗口绑定 8/7/6/4 四项 repeater 计数、L1→L4 文本由 95.0% 刷新到 80.0% · **生产级表逐表验收 5/5 PASS**（核心 + GUI 两份报告，14 项检查全通过，覆盖率 90.0%）· 生成物漂移 0/16 · wheel **20 条目**且 `__about__` 与 METADATA 双处均为 0.2.0、基础包零无条件依赖 · V1.0 史料哈希未变。

**版本策略**：`pyproject.toml` 用 `dynamic = ["version"]`，版本唯一真相源是 `src/nova_gui/__about__.py`；禁止静态 `version = "..."` 与 `__about__` 双写（坑位 99）。首个功能版为 **0.2.0**（0.1.0 是空壳史料，不回改）。

### 6.1 S1–S6 到代码的映射（法源链锚点）

| 段 | V1.0 名称 | V2.0 落点 | 机检锚点 |
| :-- | :-- | :-- | :-- |
| **S1** | 条件采集与归一化 | `cdd.parse_table` | `examples/cdd/order_table.json` |
| **S2** | 条件编译与可判定性校验 | `cdd.validate_table` | `SUBJECTIVE_WORDS` |
| **S3** | 求解与布局 | `cdd.solve` / `cdd.detect_conflicts` | `ConstraintConflict` |
| **S4** | 实例台账与状态管理 | `cdd.enumerate_instances` / `StateAudit` | `DEFAULT_DIMENSIONS` |
| **S5** | 呈现与自适应 | `LayoutNode` → `gui/viewmodel.py` → `qml/main.qml` | `LayoutNode.to_json_dict` / `root.vm.layoutRows` |
| **S6** | 验收、降级与反馈 | `cdd.compute_score` / `drill_fallback` / `scripts/check_all.py` | `Verdict` |

### 6.2 三条铁律到守卫的映射

| 铁律 | 内容 | 守卫 | 机检锚点 |
| :-- | :-- | :-- | :-- |
| **G1** | 规则先于像素 | `validate_table`（无表不得验收） | `SchemaError` |
| **G2** | 状态不越界 | `StateAudit` / `render_value` | `StateAuditError` |
| **G3** | 降级必须留痕 | `drill_fallback` / `LedgerEntry` | `DrillRecord` |

`scripts/check_all.py` 逐项解析上述编号并与代码比对；编号缺失或锚点不在源码中即阻断。

---

## 7. 门禁、RACI 与发布边界

### 7.1 门禁矩阵

| 门禁 | 检查 | 阻断级别 |
| :-- | :-- | :-- |
| 法源链 | V2.0 中 G1–G3 / S1–S6 / M1–M3 / L1–L4 / C1–C8 锚点与代码一致 | 阻断 |
| Schema | 字段、ID、权重归一、主观词 | 阻断 |
| 可判定率 | ≥ 0.95 | 阻断 |
| 确定性 | 黄金用例逐字节一致 | 阻断 |
| 四级兜底 | L1–L4 全部演练 | 阻断 |
| 越界写入 / 假零值 | 静态 + 运行时审计；GUI 只显示 `render_value` 结果 | 阻断 |
| QML 渲染链 | S5 锚点闭合、`qmllint` 零告警、offscreen 根窗口与 repeater 计数、L1–L4 刷新 | 阻断（需 `[gui]` extra） |
| 生产级表逐表验收 | manifest 每张表 14 项检查全通过；生成物漂移 0；GUI 报告 5/5 | 阻断 |
| 边界覆盖率 | ≥ 0.90 | 告警 |
| 视觉 diff | 像素差异 | 仅参考 |

### 7.2 RACI（简版）

| 活动 | 架构委员会 | 产品 | 设计 | 前端 | 质量 |
| :-- | :-- | :-- | :-- | :-- | :-- |
| 条件字典维护 | C | A/R | C | I | C |
| 条件表评审 | C | A/R | R | C | C |
| 求解器契约 | A/R | C | I | C | C |
| 算分验收 | C | C | I | R | A/R |
| 兜底演练 | I | C | I | R | A/R |

### 7.3 发布边界

本轮**零 commit / push / tag / PyPI / 站点上线**；发布动作须 CSA 明示。门禁全绿只代表“可交付评审”，不代表“已发布”。

---

## 8. 风险登记册（保留 V1.0 九项并校准）

| 风险 | 概率 | 影响 | 缓解 | 触发条件 |
| :-- | :-- | :-- | :-- | :-- |
| 条件写不细退化主观评审 | 高 | 高 | 可判定扫描 + 评审员 | decidable_rate < 0.95 |
| 约束过密求解爆炸 | 中 | 高 | 分层 + 超时退化 | 单实例 P95 > 50ms |
| 团队沿用先画图后写码 | 高 | 中 | 需求门禁要求条件表 | 条件表缺失率 > 10% |
| 特例补丁绕过冲突 | 中 | 高 | 冲突必须人工裁决 | 出现 `if special_case` |
| 假零值掩盖故障 | 中 | 高 | `render_value` 反向锁 | 缺失值渲染为 0 |
| 兜底从未演练 | 高 | 高 | CI 强制四级 | 演练级别 < 4 |
| 算后挪线 | 中 | 中 | 达标线版本化 | 达标线变更无记录 |
| LLM 条件不可判定 | 高 | 中 | 生成后过 Schema + 扫描 | 人工修订率 > 20% |
| 可访问性被遗漏 | 中 | 高 | M1 覆盖 WCAG 2.2 AA 关键项 | 扫描不通过 |

---

## 9. 十二个月路线图（按实测重排）

| 阶段 | 时间 | 目标 | 出口准则 |
| :-- | :-- | :-- | :-- |
| **Phase 0（本轮）** | 已完成 | 法源校准 + CDD 零依赖核心 + 门禁 | 本文件落盘；`check_all` 全绿；pytest 全绿 |
| **Phase 1（已完成）** | 1–2 月 | 条件字典、模板、评审流程、QML 渲染适配 | **QML 渲染适配 + 生产级表逐表验收本轮完成**：5 业务域 × 14 项检查全通过；真实客户表按 manifest 接入后复用同一门禁 |
| **Phase 2** | 3–5 月 | L1/L2 试点、CI 集成、越界写入拦截 | 试点满足度 ≥ 0.80；兜底四级演练通过 |
| **Phase 3** | 6–9 月 | 组件库条件契约、AST 一致性、算分平台 | 条件-代码一致率 ≥ 95%；满足度 ≥ 0.85 |
| **Phase 4** | 10–12 月 | LLM 翻译层（可选 extra）、NDD/IDD 联调 | 生成可判定率 ≥ 90%；人工修订率 ≤ 20% |

---

## 10. 验收 Checklist（V2.0 收口）

> 本轮已对**生产级样本集 5 张表**逐表核验（每表 14 项检查，核心 + GUI 两份报告）；真实客户生产表尚未提供，接入后须按同一 manifest 重跑，不因样本通过而自动勾选。

- [x] V1.0 原件哈希未变，本文件逐条校准 C1–C8 有代码落点
- [x] 所有条件表通过 Schema、权重归一 = 1、decidable_rate ≥ 0.95（5/5）
- [x] M1 100%；M2 在非 L4 100%，L4 仅 `M2_SURVIVAL`（5/5）
- [x] 四级兜底 100% 自动演练，放弃条件全部留痕（5/5）
- [x] 越界写入 0、假零值 0（缺失值渲染「未知」逐表核验）
- [x] 黄金用例逐字节可复现，算分公式与 §4.2 一致
- [x] `check_all` 38/38；pytest 37 passed；ruff / mypy / qmllint 净
- [x] QML 渲染链对生产级样本表逐表验收（GUI 报告 5/5 PASS）
- [x] 零 commit / push / tag / PyPI（发布须 CSA 明示）
- [ ] 真实客户生产表接入 manifest 后逐表重跑（当前无真实表可验）

> **规则先于像素，约束长出界面；账本定夺生死，史料不回改。**
