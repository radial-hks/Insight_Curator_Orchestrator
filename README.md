# Insight Curator

> 自我进化的智能信息策展系统 —— 6 阶段全链路自动化，从 RSS 到 Obsidian 金字塔简报。

## 核心理念

每天面对数百条 RSS 推送，真正值得深读的可能只有 10 篇。Insight Curator 用 **「粗筛 → 精评 → 精读 → 沉淀」** 的级联流水线帮你完成筛选，并从你在 Obsidian 中的阅读反馈里学习偏好，**动态进化打分标准**。

```
收集(FreshRSS) → 粗筛(关键词) → 打分(Claude) → 精读(Playwright) → 简报(金字塔) → 归档(Obsidian)
                                      ↑                                                    |
                                      └──── 偏好挖掘 ← 反馈扫描 ← ──────────────────────────┘
```

## 快速开始

### 1. 环境准备

```bash
# 需要 Python 3.10+，推荐使用 uv 管理虚拟环境
uv venv && source .venv/bin/activate

# 安装核心依赖
uv pip install -e .

# (可选) 安装开发依赖
uv pip install -e ".[dev]"

# (可选) 安装浏览器抓取功能
uv pip install -e ".[browser]"
playwright install chromium
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，填入必需配置：

```env
# ------ RSS 数据源 ------
# 方式 A：FreshRSS Google Reader API（需要 USER + TOKEN）
INSIGHT_FRESHRSS_URL=https://your-freshrss.com/api/greader.php
INSIGHT_FRESHRSS_USER=your_username
INSIGHT_FRESHRSS_TOKEN=your_api_token

# 方式 B：直连 RSS URL（URL 含 ? 查询参数时自动启用，无需 USER/TOKEN）
# INSIGHT_FRESHRSS_URL=http://rss.example.com/i/?a=rss&rid=xxx&user=xxx&token=xxx&hours=168

# ------ LLM 配置 ------
INSIGHT_LLM_PROVIDER=claude                    # claude 或 openai（默认: claude）
ANTHROPIC_API_KEY=sk-ant-your-key-here         # Claude 模式必填
# INSIGHT_OPENAI_API_KEY=sk-your-key-here      # OpenAI 模式必填
# INSIGHT_OPENAI_BASE_URL=https://api.openai.com/v1  # 自定义端点（兼容百度千帆等）
# INSIGHT_OPENAI_MODEL=your-model-name         # OpenAI 模式模型名
# INSIGHT_CLAUDE_MODEL=claude-sonnet-4-20250514

# ------ 输出 ------
INSIGHT_OBSIDIAN_ROOT=~/Documents/ObsidianVault

# ------ 可选 - 流水线参数 ------
INSIGHT_BATCH_SIZE=50              # 每次拉取文章数 (默认: 50)
INSIGHT_TOP_K=10                   # 选取 Top K 篇 (默认: 10)
INSIGHT_MIN_SCORE=60               # 最低分数阈值 (默认: 60)
INSIGHT_MAX_CONCURRENT=3           # 最大并发 API 调用 (默认: 3)
INSIGHT_ENABLE_EVOLUTION=false     # 开启自我进化 (默认: false)
INSIGHT_ENABLE_BROWSER=false       # 开启浏览器全文抓取 (默认: false)
INSIGHT_LOG_LEVEL=INFO             # 日志级别 (默认: INFO)
```

### 3. 运行

```bash
# 执行完整流水线
python main.py --run

# 试运行（不写入 Obsidian）
python main.py --run --dry-run

# 开启自我进化（从 Obsidian 反馈学习偏好）
python main.py --run --enable-evolution
```

## CLI 完整用法

```
python main.py [选项]

流水线执行:
  --run                  运行完整流水线
  --batch-size N         拉取文章数量 (默认: 50)
  --top-k N              选取 Top K 篇文章 (默认: 10)
  --min-score N          最低分数阈值 (默认: 60)
  --enable-evolution     开启自我进化（从阅读反馈更新打分标准）
  --dry-run              试运行，简报输出到终端而非 Obsidian

运维控制:
  --force                强制运行（即使今日简报已存在）
  --no-lock              跳过文件锁（不建议在 cron 中使用）
  --env-file PATH        指定环境变量文件 (默认: .env)
  --project-path PATH    指定项目根路径

状态查询:
  --show-criteria        显示当前打分标准
  --rollback-criteria V  回滚打分标准到指定版本
  --status               显示上次运行状态
```

## 流水线架构

### 6 阶段流水线

| 阶段 | 模块 | 引擎 | 说明 |
|:---:|------|------|------|
| 0 | 自我进化 | Scanner → Miner → Synthesizer | 扫描 Obsidian 反馈 → 挖掘偏好 → 重写打分标准 |
| 1 | 收集 | `Collector` (FreshRSS API) | 增量拉取，游标防重复，确定性 SHA-256 ID |
| 2 | 粗筛 | `TriageEngine` (关键词) | 基于 `keywords.json` 的关键词过滤，空结果自动回退 |
| 3 | 打分 | `Evaluator` (Claude API) | 共鸣度 + 新颖度双维度，并发评估，来源加权 |
| 4 | 精读 | `BrowserExecutor` (Playwright) | 无头浏览器全文抓取，域名熔断 + 降级为 RSS 摘要 |
| 5 | 沉淀 | `PyramidGenerator` + `ObsidianIO` | 金字塔简报生成，原子写入 Obsidian |

### 评分机制

每篇文章在两个维度上打分 (0-100)：

- **共鸣度 (Resonance)** — 与用户兴趣的匹配程度，权重 60%
- **新颖度 (Novelty)** — 提供的新信息量，权重 40%

最终分数 = `resonance × 0.6 + novelty × 0.4`，再叠加 `keywords.json` 中的来源加分/扣分（如 `arxiv.org +10`），上下限 0-100。

### 自我进化闭环

系统通过读取你在 Obsidian 中的行为信号来进化：

- ✅ **勾选的文章** → 高价值信号（提升相似主题权重）
- ❌ **未勾选的文章** → 低价值信号（降低相似主题权重）
- 🖍 **高亮段落** → 精准兴趣点
- 🏷 **手动标签** → 显式偏好声明
- ✏️ **文件编辑** → 深度参与信号

这些信号被 `PreferenceMiner` 聚合为偏好画像，再由 `PromptSynthesizer` 重写 `scoring_criteria.md`。

## 项目结构

```
Insight_Curator_Orchestrator/
├── main.py                          # CLI 入口
├── pyproject.toml                   # 项目配置与依赖
├── .env.example                     # 环境变量模板
│
├── src/                             # 核心引擎
│   ├── orchestrator.py              # 主控编排器（6 阶段调度）
│   ├── collector/                   # RSS 收集器（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── fetch_rss.py
│   ├── evaluator/                   # 语义打分（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── semantic_score.py
│   ├── triage/                      # 关键词粗筛（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── local_triage.py
│   ├── pyramid/                     # 金字塔简报（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── generate_brief.py
│   ├── browser/                     # Playwright 抓取（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── fetch_content.py
│   ├── scanner/                     # 反馈扫描（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── scan_feedback.py
│   ├── miner/                       # 偏好挖掘（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── mine_preferences.py
│   ├── synthesizer/                 # Prompt 重写（从 skills/ 迁入）
│   │   ├── __init__.py
│   │   └── synthesize_prompt.py
│   ├── models/                      # LLM 客户端
│   │   ├── base.py                  # BaseLLMClient 抽象接口
│   │   ├── claude_client.py         # Claude API 封装（指数退避重试）
│   │   ├── openai_client.py         # OpenAI 兼容 API 封装（适配 Anthropic 响应格式）
│   │   └── factory.py               # Provider 工厂（根据 INSIGHT_LLM_PROVIDER 选择）
│   ├── config/
│   │   └── manager.py               # Pydantic 配置管理
│   ├── state/
│   │   ├── manager.py               # 持久化状态（原子写入、游标、版本化）
│   │   └── schemas.py               # 数据模型定义
│   └── utils/
│       ├── io.py                    # 共享原子写入工具
│       ├── logger.py                # 结构化日志（阶段 Emoji 格式化）
│       ├── metrics.py               # 流水线指标追踪
│       ├── obsidian_io.py           # Obsidian 文件读写
│       └── scheduler.py             # 文件锁 + 幂等性守卫
│
├── skills/                          # Skill 定义（非 Python 包）
│   ├── collector/
│   │   ├── SKILL.md                 # Skill 元数据 + Agent 指令
│   │   └── config/rss_sources.json  # RSS 配置
│   ├── evaluator/
│   │   ├── SKILL.md
│   │   └── config/scoring_criteria.md
│   ├── triage/
│   │   ├── SKILL.md
│   │   └── config/triage_prompt.txt
│   ├── pyramid/
│   │   ├── SKILL.md
│   │   └── templates/pyramid_brief.md
│   ├── browser/
│   │   └── SKILL.md
│   ├── scanner/
│   │   └── SKILL.md
│   ├── miner/
│   │   └── SKILL.md
│   ├── synthesizer/
│   │   └── SKILL.md
│   └── orchestrator/
│       ├── SKILL.md
│       ├── config/pipeline.yaml
│       └── run_today.sh
│
├── config/                          # 全局配置
│   ├── keywords.json                # 粗筛关键词 + 来源加权
│   └── com.insight-curator.plist    # macOS launchd 调度模板
│
├── deploy/                          # 部署文件
│   └── openclaw/                    # OpenClaw 部署
│       ├── insight-curator/         # Skill 源文件（文件夹名 = skill name）
│       │   ├── SKILL.md             #   Skill 元数据 + Agent 指令
│       │   └── scripts/run_pipeline.sh  # Wrapper 脚本
│       ├── insight-curator.env.example  # 环境变量模板
│       └── install.sh               # 一键安装到 ~/.openclaw/
│
├── docs/                            # 文档
│   └── OPENCLAW_SETUP.md            # OpenClaw 集成配置指南
│
├── memory/                          # 持久化状态（运行时生成，.gitignore）
│   ├── rss_cursor.json              # RSS 增量游标
│   ├── scoring_criteria.md          # 动态打分标准（自我进化）
│   ├── buffer/                      # 阶段间中间数据
│   └── logs/                        # 运行日志与历史版本
│       ├── pipeline_runs/           # 流水线运行记录
│       └── history_prompts/         # 打分标准版本历史
│
└── tests/                           # 测试套件 (68 tests)
    ├── test_state_manager.py        # 状态管理 (16 tests)
    ├── test_collector.py            # RSS 解析 (6 tests)
    ├── test_evaluator.py            # 打分逻辑 (8 tests)
    ├── test_obsidian_io.py          # 文件读写 (7 tests)
    ├── test_pipeline.py             # 集成测试 (4 tests)
    ├── test_openai_client.py        # OpenAI 兼容客户端 (23 tests)
    └── test_scheduler.py            # 调度锁 (4 tests)
```

## 输出示例

生成的 Obsidian 日报 (`Agent_Inbox/Daily_Brief_2026-04-05.md`)：

```markdown
# Daily Brief - 2026-04-05

## 🔝 塔尖
- Agent 的核心竞争力在于 Harness 而非模型本身：上下文管理、工具编排和评估循环决定了编码效率
- 架构模式趋向标准化（规划-生成-评估分离），但工具层仍在碎片化

---
## 🎯 塔腰

### Agent 架构与编排模式
Agent 框架从单体走向分层协作的结构性演进。

- [三智能体协作架构 (Three-Agent Harness)](url)
  - **Score:** 80/100 (Res 78 / Nov 72)
  - **Insight:** 将规划、生成、评估分离为独立 Agent，通过显式反馈循环解决长时间自主编码中的一致性问题。

- [编程智能体的核心组件](url)
  - **Score:** 67/100 (Res 77 / Nov 52)
  - **Insight:** Coding Agent 需要六个关键 Harness 组件——Repo Context、Prompt Caching、Tool Calling、Context Trimming、Session Memory 和 Sub-agent Delegation。

---
## 📝 塔基
- [ ] 评估 Anthropic 三 Agent 模式在自主编码工作流中的应用
- [ ] 对照六组件框架审计当前 Coding Harness 的完整性
- [ ] 跟进 Simon Willison 的 research-llm-apis 仓库关于多 Provider 工具执行的设计模式
```

## 定时调度 (macOS)

使用 launchd 实现每日自动运行：

```bash
# 1. 编辑 plist 模板，修改路径
vim config/com.insight-curator.plist

# 2. 安装到 launchd
cp config/com.insight-curator.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.insight-curator.plist

# 3. 查看状态
launchctl list | grep insight

# 4. 卸载
launchctl unload ~/Library/LaunchAgents/com.insight-curator.plist
```

默认调度时间为每天 **08:00**，可在 plist 中修改。

## 开发指南

### 运行测试

```bash
# 全部测试
pytest

# 带详细输出
pytest -v

# 单个文件
pytest tests/test_evaluator.py
```

### 代码检查

```bash
# Lint
ruff check src/ main.py tests/

# 格式化
ruff format src/ main.py tests/
```

### 架构决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 包管理 | editable install (`pip install -e .`) | 统一导入路径，无 `sys.path` hack |
| LLM 客户端 | 共享 `BaseLLMClient` + 工厂模式 | `create_llm_client()` 按 `INSIGHT_LLM_PROVIDER` 选择 Provider，OpenAI 适配器包装为 Anthropic 响应格式 |
| API 可靠性 | 指数退避重试（3 次 / 基础 1s） | RateLimit + 5xx 自动重试，4xx 快速失败 |
| 配置 | Pydantic + 环境变量优先 | 类型安全，部署灵活 |
| 持久化 | 原子写入 (`tempfile` → `os.rename`) | 防止写入中断导致数据损坏 |
| 并发 | `asyncio.Semaphore` + `gather` | 控制 API 并发度，提升吞吐 |
| 异步兼容 | `asyncio.to_thread()` 包装同步 SDK | 不阻塞事件循环 |
| 浏览器 | Playwright + 域名熔断器 | 性能好，连续 3 次失败自动跳过该域名 |
| 文章 ID | SHA-256 哈希 (确定性) | 跨进程稳定，避免 `hash()` 随机化 |

### 关键词配置

`config/keywords.json` 控制粗筛和来源加权：

```json
{
  "keywords": {
    "tech": ["LLM", "agent", "RAG", "distributed"],
    "exclude": ["sponsored", "advertisement"]
  },
  "sources": {
    "bonus": { "arxiv.org": 10 },
    "penalty": { "medium.com": 5 }
  }
}
```

- `keywords.tech` — Phase 2 粗筛关键词，命中任一则保留
- `sources.bonus/penalty` — Phase 3 打分时叠加到总分上

## 故障排查

| 问题 | 排查方向 |
|------|----------|
| `Missing required environment variables` | 检查 `.env` 是否存在且包含所有必需变量 |
| `FreshRSS 连接失败` | Google Reader 模式：确认 URL / 用户名 / Token；直连模式：确认 URL 含完整查询参数 |
| `Claude API 报错` | 检查 `ANTHROPIC_API_KEY` 是否有效，API 会自动重试 RateLimit |
| `OpenAI API 报错` | 检查 `INSIGHT_OPENAI_API_KEY` / `INSIGHT_OPENAI_BASE_URL` / `INSIGHT_OPENAI_MODEL` |
| `Unknown LLM provider` | `INSIGHT_LLM_PROVIDER` 仅支持 `claude` 或 `openai` |
| `Obsidian 写入失败` | 检查 `INSIGHT_OBSIDIAN_ROOT` 路径是否正确 |
| `Pipeline is already running` | 上次运行未正常退出，删除 `memory/.pipeline.lock` |
| `Today's brief already exists` | 使用 `--force` 强制重新运行 |
| `Playwright 未安装` | 执行 `uv pip install -e ".[browser]" && playwright install chromium` |

## 技术栈

- **Python 3.10+** / asyncio
- **Anthropic SDK** — Claude API 语义评估（指数退避重试）
- **OpenAI SDK** — OpenAI 兼容 API（支持百度千帆等自定义端点）
- **Playwright** — 无头浏览器全文抓取（可选）
- **Pydantic v2** — 配置与数据验证
- **pytest + pytest-asyncio** — 异步测试框架
- **ruff** — Lint + 格式化

## 相关文档

- [OpenClaw 集成配置指南](./docs/OPENCLAW_SETUP.md) — 接入 OpenClaw 的完整步骤（Skill 安装、环境变量、Cron 定时任务）
- [架构设计文档](./Insight_Curator_Orchestrator.md) — 全链路设计理念与 Skill 定义
- [实施计划](./IMPLEMENTATION_PLAN.md) — 分阶段实施记录

## License

MIT
