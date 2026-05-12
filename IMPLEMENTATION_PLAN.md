# Insight Curator Orchestrator — 全链路实现计划

> **最后更新**: 2026-04-02 | ✅ 全部 4 个 Phase (17 个任务) 已完成

## 实施进度

| Phase | 状态 | 内容 |
|-------|------|------|
| Phase 0: 架构治理 | ✅ 已完成 | 消除双重实现、统一导入、Claude客户端、配置管理、结构化日志 |
| Phase 1: 测试加固 | ✅ 已完成 | 45个单元/集成测试、并发API调用 |
| Phase 2: 自我进化 | ✅ 已完成 | 反馈扫描器、偏好挖掘器、Prompt合成器、闭环集成 |
| Phase 3: 深度阅读 | ✅ 已完成 | Playwright浏览器执行器(stealth+熔断)、精读集成(降级策略) |
| Phase 4: 运维增强 | ✅ 已完成 | Pipeline指标追踪、文件锁+幂等性、launchd调度、CLI增强(dry-run/status/rollback) |

## 1. 项目核心目标

**Insight Curator** 是一个 6 阶段智能信息策展流水线，目标是实现从 RSS 信息收集到 Obsidian 知识沉淀的全链路自动化：

```
收集(FreshRSS) → 粗筛(关键词/本地LLM) → 打分(Claude) → 挖掘(偏好进化) → 精读(浏览器) → 沉淀(金字塔简报→Obsidian)
```

核心价值：**自我进化的品味引擎** —— 系统从用户阅读行为中学习偏好，动态调整打分标准。

---

## 2. 当前实现状态总览

### ✅ 已完成（~40%，Phase 1 MVP 基本可用）

| 模块 | 文件 | 质量 | 说明 |
|------|------|------|------|
| 状态管理 | `src/state/manager.py` (290 LOC) | ⭐⭐⭐ | 原子写入、游标管理、Buffer、版本化，生产级 |
| RSS 收集 | `src/collector/fetch_rss.py` (245 LOC) | ⭐⭐⭐ | FreshRSS API、增量拉取、HTML 清洗 |
| 语义打分 | `src/evaluator/semantic_score.py` (199 LOC) | ⭐⭐⭐ | Claude Tool Use、共鸣+新颖双维度、Top-K |
| 简报生成 | `src/pyramid/generate_brief.py` (183 LOC) | ⭐⭐ | 金字塔原理、Obsidian 优化格式 |
| Obsidian IO | `src/utils/obsidian_io.py` (129 LOC) | ⭐⭐⭐ | 原子写入、YAML frontmatter、自动建目录 |
| 主编排器 | `src/orchestrator.py` (148 LOC) | ⭐⭐ | 5 阶段流水线、状态跟踪、错误处理 |
| 关键词粗筛 | `src/triage/local_triage.py` (110 LOC) | ⭐⭐ | 正则匹配、包含/排除模式 |

### ⚠️ Stub/占位（~50%）

| 模块 | 完成度 | 说明 |
|------|--------|------|
| 反馈扫描 (Scanner) | ~15% | 仅打印文件名，返回空列表 |
| 偏好挖掘 (Miner) | ~10% | 返回空字典，无实际逻辑 |
| Prompt 合成 (Synthesizer) | ~70% | Claude 调用代码存在，但未接入流水线 |
| 浏览器抓取 (Browser) | ~5% | 纯占位，无 Playwright 集成 |
| 本地 LLM 粗筛 | ~5% | `raise NotImplementedError` |

### ❌ 完全缺失（~10%）

- 测试代码：3 个测试文件全部 0 字节
- 模型客户端：`src/models/base.py` 和 `claude_client.py` 均为空文件
- 并发 API 调用：代码注释提及但未实现
- 结构化日志：`src/utils/logger.py` 为空文件
- CI/CD：无任何流水线配置

---

## 3. 🔴 关键架构问题

### 3.1 双重实现冗余

代码库存在 **三套并行实现**，是最大的技术债：

```
位置 1: src/collector/*.py, src/evaluator/*.py 等  ← 已迁移到 src/
位置 2: skills/*/scripts/*.py   ← 旧结构，已删除（代码迁入 src/）
位置 3: skills/insight-pipeline/ ← 第三个入口点，包装了 src/
```

**问题**：
- 同一逻辑维护在两处（collector/evaluator/pyramid 各有两份）
- ~512 LOC 冗余代码（占总量 20%）
- 三个不同的入口点 (`main.py`, `run_pipeline.py` ×2)

### 3.2 导入路径混乱

三种不同的导入策略共存：
- `main.py`: `from src.orchestrator import ...`
- `skills/orchestrator/`: `sys.path.insert(0, ...) + from state.manager import ...`
- `skills/insight-pipeline/`: `sys.path.insert(0, ...) + from src.orchestrator import ...`

### 3.3 Claude 客户端重复初始化

`evaluator`、`pyramid`、`synthesizer` 三处各自创建 `Anthropic()` 实例，硬编码模型名称，无法统一切换模型或管理 API Key。

### 3.4 配置加载方式不统一

JSON / YAML / 硬编码默认值三种方式混用，无统一的配置管理器。

---

## 4. 实施计划

### Phase 0: 架构治理（基础设施）✅ 已完成

> 目标：消除技术债，建立坚实基础

#### T0.1 消除双重实现

- 确认 `src/` 为唯一 canonical 实现
- 删除 `src/skills/` 下的重复文件（collector.py, evaluator.py, pyramid.py 及空文件）
- 删除 `skills/insight-pipeline/` 目录（第三入口点）
- 将 `skills/*/scripts/*.py` 代码迁入 `src/` 对应子模块（如 `skills/collector/scripts/fetch_rss.py` → `src/collector/fetch_rss.py`）
- 删除 `skills/` 下的 `scripts/` 目录和 `__init__.py`（skills/ 不再是 Python 包）
- 更新 `src/orchestrator.py` 的导入路径，统一指向 `src/` 子模块
- 验证 `main.py` → `src/orchestrator.py` → `src/*/*.py` 的调用链

#### T0.2 统一导入策略

- 在 `pyproject.toml` 中添加 `[tool.setuptools.packages.find]` 配置，使 `src` 可被正确发现
- 消除所有 `sys.path.insert()` hack
- 统一使用绝对导入 (`from src.collector.fetch_rss import Collector`)
- 确保项目根目录作为 Python path 即可解析所有模块

#### T0.3 实现 Claude 客户端

- 实现 `src/models/base.py`：定义 `BaseLLMClient` 抽象接口
- 实现 `src/models/claude_client.py`：封装 Anthropic SDK
  - 统一模型名称配置
  - API Key 管理
  - 请求重试 + 指数退避
  - 可选的速率限制
- 重构 `evaluator`、`pyramid`、`synthesizer` 使用共享客户端

#### T0.4 统一配置管理

- 创建 `src/config/manager.py`：统一配置加载器
  - 支持 YAML/JSON/环境变量
  - Pydantic Schema 验证
  - 默认值 + 覆盖机制
- 将分散的配置加载逻辑迁移到 ConfigManager
- 增加启动时配置校验（fail-fast）

#### T0.5 实现结构化日志

- 实现 `src/utils/logger.py`
  - 结构化日志（JSON 格式可选）
  - 按阶段标记日志上下文
  - 文件 + 控制台双输出
  - 日志级别可配置
- 替换所有 `print()` 为 logger 调用

---

### Phase 1: 测试覆盖 + MVP 加固 ✅ 已完成

> 目标：为已有功能建立安全网，修复已知问题

#### T1.1 核心模块测试

- `tests/test_state_manager.py`：
  - 原子写入在异常时不损坏文件
  - 游标正确递增
  - Buffer JSONL 读写一致性
  - 打分标准版本化与回滚
- `tests/test_collector.py`：
  - Mock FreshRSS API 响应
  - XML 解析容错（畸形输入）
  - 增量游标逻辑
  - HTML 清洗正确性
- `tests/test_evaluator.py`：
  - Mock Claude API
  - 打分计算 `int(resonance * 0.6 + novelty * 0.4)` 正确性
  - Top-K 筛选逻辑
  - 单篇文章评分失败不影响批次
- `tests/test_pyramid.py`：
  - Mock Claude API
  - 输出包含塔尖/塔腰/塔基结构
  - 空文章列表返回默认模板
- `tests/test_obsidian_io.py`：
  - 原子写入成功路径
  - 写入失败时 .tmp 被清理
  - YAML frontmatter 格式正确

#### T1.2 集成测试

- `tests/test_pipeline.py`：
  - 全 Mock 端到端流水线
  - 各阶段错误传播测试
  - 空数据 / 少量数据 / 全部被过滤场景

#### T1.3 实现并发 API 调用

- 在 `evaluator` 中使用 `asyncio.Semaphore` + `asyncio.gather()`
- 可配置并发数（默认 3-5）
- 错误隔离：单篇失败不阻塞批次
- 预期性能提升 3-5x

---

### Phase 2: 自我进化闭环 ✅ 已完成

> 目标：实现系统的核心差异化能力——品味自进化

#### T2.1 反馈扫描器 (Scanner)

- 重写 `src/scanner/scan_feedback.py`
- 实现逻辑：
  - 扫描 Obsidian Agent_Inbox 目录下近 N 天的 Daily Brief
  - 检测用户交互信号：
    - `- [x]` 勾选 = 高价值文章
    - `- [ ]` 未勾选 = 被忽略文章
    - `==高亮文本==` = 重点关注内容
    - 新增 `#标签` = 主题兴趣
    - 文件修改时间 vs 创建时间 = 是否被阅读
  - 输出结构化反馈信号列表

#### T2.2 偏好挖掘器 (Miner)

- 重写 `src/miner/mine_preferences.py`
- 实现逻辑：
  - 从反馈信号中提取高频关键词
  - 统计偏好来源（哪些域名的文章被勾选率高）
  - 使用 Claude 进行语义主题聚类
  - 识别新兴兴趣 vs 衰退兴趣
  - 输出 `{"emerging_topics": [...], "preferred_sources": [...], "avoid_keywords": [...]}`

#### T2.3 Prompt 合成器集成 (Synthesizer)

- 将现有的 `synthesize_prompt.py` 接入流水线
- 在编排器中增加"进化阶段"（在收集之前执行）
- 实现打分标准的版本控制（利用已有的 `logs/history_prompts/`）
- 增加安全护栏：进化幅度限制，防止品味漂移

#### T2.4 闭环集成

- 修改 `src/orchestrator.py`，在 pipeline 开头增加：
  1. `scanner.scan()` → 反馈信号
  2. `miner.mine(signals)` → 偏好洞察
  3. `synthesizer.synthesize(preferences, current_criteria)` → 更新打分标准
- 增加进化日志记录
- 支持 `--skip-evolution` 参数跳过进化阶段

---

### Phase 3: 深度阅读能力

> 目标：从 RSS 摘要升级到全文分析

#### T3.1 浏览器执行器 (Browser Executor)

- 重写 `src/browser/fetch_content.py`
- 技术选型：Playwright (async)
- 实现功能：
  - 隐身浏览器池（并发度上限 3）
  - 反检测：注入 stealth 脚本、拦截图片/CSS 减少负载
  - 页面提纯：注入 Readability.js → 提取正文 → 转为 Markdown
  - 超时与重试：单页最多 30s，失败自动降级为 RSS 摘要
  - 403/反爬熔断：连续 3 次失败则跳过该域名
- 在 `pyproject.toml` 中添加 `playwright` 依赖

#### T3.2 精读集成

- 修改编排器的"精读阶段"
- 对 Top-K 文章并发调用浏览器抓取
- 降级策略：浏览器失败 → 使用 RSS 摘要
- 将全文内容传入 `PyramidGenerator`，提升简报质量

---

### Phase 4: 运维与可观测性

> 目标：使系统稳定可靠地长期运行

#### T4.1 可观测性增强

- 每个阶段记录执行耗时
- API 调用计数与成本估算
- 错误率监控与告警阈值
- Pipeline 运行历史分析

#### T4.2 定时调度

- 支持 cron / launchd 定时触发
- 增加幂等性保证（同一天重复运行不会产生重复简报）
- 增加锁机制防止并发执行

#### T4.3 交互增强

- CLI 命令扩展：
  - `--dry-run`：只收集+打分，不写入 Obsidian
  - `--stage <name>`：只运行特定阶段
  - `--show-criteria`：显示当前打分标准
  - `--rollback-criteria <version>`：回滚打分标准
- 未来可选：Telegram Bot 集成

---

## 5. 依赖关系

```
Phase 0 (架构治理)
  ├── T0.1 消除双重实现
  ├── T0.2 统一导入策略 (依赖 T0.1)
  ├── T0.3 实现 Claude 客户端
  ├── T0.4 统一配置管理
  └── T0.5 实现结构化日志

Phase 1 (测试 + 加固) ← 依赖 Phase 0
  ├── T1.1 核心模块测试 (依赖 T0.1, T0.2)
  ├── T1.2 集成测试 (依赖 T1.1)
  └── T1.3 并发 API 调用 (依赖 T0.3)

Phase 2 (自我进化) ← 依赖 Phase 1
  ├── T2.1 反馈扫描器
  ├── T2.2 偏好挖掘器 (依赖 T2.1)
  ├── T2.3 Prompt 合成器集成 (依赖 T2.2)
  └── T2.4 闭环集成 (依赖 T2.1, T2.2, T2.3)

Phase 3 (深度阅读) ← 可与 Phase 2 并行
  ├── T3.1 浏览器执行器
  └── T3.2 精读集成 (依赖 T3.1)

Phase 4 (运维) ← 依赖 Phase 1
  ├── T4.1 可观测性增强
  ├── T4.2 定时调度
  └── T4.3 交互增强
```

---

## 6. 关键决策点

1. **`src/` 目录结构**：`src/` 用于所有 Python 代码（含从 skills/ 迁入的模块），`skills/` 仅保留 SKILL.md 和配置文件（非 Python 包）
2. **本地 LLM 选型**：Ollama (Qwen2.5) vs omlx —— 取决于 M4 硬件上的实测性能
3. **浏览器方案**：Playwright (推荐，原生 async) vs Selenium
4. **日志框架**：标准库 logging (简单) vs loguru (更好的 DX)
5. **Phase 2 vs Phase 3 优先级**：自我进化闭环（核心差异化）vs 全文抓取（内容质量提升）
