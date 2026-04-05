# OpenClaw 集成配置指南

> 将 Insight Curator 流水线接入 OpenClaw，实现通过 Telegram/WhatsApp/Slack/Discord 等频道触发和接收每日智能简报，支持定时 Cron 自动执行。

---

## 目录

1. [架构概览](#架构概览)
2. [前置条件](#前置条件)
3. [Step 1：配置环境变量](#step-1配置环境变量)
4. [Step 2：安装 Skill](#step-2安装-skill)
5. [Step 3：验证 Skill](#step-3验证-skill)
6. [Step 4：配置定时任务 (Cron)](#step-4配置定时任务-cron)
7. [使用方式](#使用方式)
8. [高级配置](#高级配置)
9. [故障排查](#故障排查)

---

## 架构概览

```
用户 ──→ Telegram / WhatsApp / Slack / Discord
              │
              ▼
         OpenClaw Agent
              │
              ▼
    Skill: insight-curator
              │
              ▼
    run_pipeline.sh (wrapper)
              │
              ▼
    python main.py --run
     ┌────────┼────────┐
     ▼        ▼        ▼
  FreshRSS  Claude   Obsidian
  (RSS源)   (评分)   (归档)
              │
              ▼
    Daily Brief → stdout → OpenClaw → 用户频道
```

**关键路径**：

| 组件 | 路径 |
|------|------|
| 项目根目录 | `/Users/radial/code/AgentFactory/Insight_Curator_Orchestrator` |
| Skill 定义 | `~/.openclaw/workspace/skills/insight-curator/SKILL.md` |
| Wrapper 脚本 | `~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh` |
| 环境变量 (OpenClaw) | `~/.insight-curator.env` |
| 环境变量 (本地) | `<项目根>/.env` |
| Cron 配置 | `~/.openclaw/cron/jobs.json` |
| 输出目录 | `$INSIGHT_OBSIDIAN_ROOT/Agent_Inbox/Daily_Brief_YYYY-MM-DD.md` |

---

## 前置条件

- **OpenClaw** 已安装并运行（`openclaw --version`）
- **Python 3.10+** 及 uv 虚拟环境
- **Insight Curator** 已完成本地安装：
  ```bash
  cd /Users/radial/code/AgentFactory/Insight_Curator_Orchestrator
  uv venv && source .venv/bin/activate
  uv pip install -e .
  ```
- **FreshRSS** 实例可访问（Google Reader API 或直连 RSS URL）
- **LLM API Key**（Claude 或 OpenAI 兼容）

---

## Step 1：配置环境变量

OpenClaw 运行 Skill 时不会 source `~/.zshrc`，需要独立的环境变量文件。

### 1.1 创建配置文件

```bash
cp ~/.insight-curator.env.example ~/.insight-curator.env
chmod 600 ~/.insight-curator.env   # 限制读取权限（含 API Key）
```

### 1.2 编辑配置

```bash
vim ~/.insight-curator.env
```

**必需配置**：

```bash
# ------ RSS 数据源 ------

# 方式 A：FreshRSS Google Reader API
export INSIGHT_FRESHRSS_URL=https://your-freshrss.com/api/greader.php
export INSIGHT_FRESHRSS_USER=your_username
export INSIGHT_FRESHRSS_TOKEN=your_api_token

# 方式 B：直连 RSS URL（URL 含 ? 参数时自动启用，无需 USER/TOKEN）
# export INSIGHT_FRESHRSS_URL=http://rss.example.com/i/?a=rss&rid=xxx&user=xxx&token=xxx&hours=168

# ------ 输出目标 ------
export INSIGHT_OBSIDIAN_ROOT=~/obsidian/OpenClaw_R

# ------ LLM 配置 ------
export INSIGHT_LLM_PROVIDER=claude
export ANTHROPIC_API_KEY=sk-ant-your-actual-key-here
```

**可选配置**（取消注释按需调整）：

```bash
# OpenAI 兼容模式（使用百度千帆等第三方 API）
# export INSIGHT_LLM_PROVIDER=openai
# export INSIGHT_OPENAI_API_KEY=sk-your-key
# export INSIGHT_OPENAI_BASE_URL=https://qianfan.baidubce.com/v2
# export INSIGHT_OPENAI_MODEL=your-model-name

# 流水线参数
# export INSIGHT_BATCH_SIZE=50
# export INSIGHT_TOP_K=10
# export INSIGHT_MIN_SCORE=60
# export INSIGHT_MAX_CONCURRENT=3
# export INSIGHT_CLAUDE_MODEL=claude-sonnet-4-20250514
# export INSIGHT_ENABLE_EVOLUTION=false
# export INSIGHT_LOG_LEVEL=INFO
```

> **安全提醒**：`~/.insight-curator.env` 包含 API 密钥，请确保 `chmod 600`，且不要提交到版本控制。

### 1.3 验证配置

```bash
source ~/.insight-curator.env
echo "Provider: $INSIGHT_LLM_PROVIDER"
echo "RSS URL: $INSIGHT_FRESHRSS_URL"
echo "Obsidian: $INSIGHT_OBSIDIAN_ROOT"
# 确认 API Key 已加载（只看前 10 字符）
echo "API Key: ${ANTHROPIC_API_KEY:0:10}..."
```

---

## Step 2：安装 Skill

项目仓库中维护了 Skill 源文件，通过安装脚本部署到 OpenClaw 运行时路径。

### 2.1 一键安装

```bash
cd /Users/radial/code/AgentFactory/Insight_Curator_Orchestrator
./deploy/openclaw/install.sh
```

脚本会将以下文件复制到 OpenClaw 运行时目录：

```
deploy/openclaw/                          →  运行时路径
├── insight-curator/
│   ├── SKILL.md                          →  ~/.openclaw/workspace/skills/insight-curator/SKILL.md
│   └── scripts/run_pipeline.sh           →  ~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh
└── insight-curator.env.example           →  ~/.insight-curator.env.example
```

其他安装选项：

```bash
./deploy/openclaw/install.sh --diff    # 仅查看源文件与已安装版本的差异
./deploy/openclaw/install.sh --force   # 强制覆盖（跳过提示）
```

### 2.2 验证安装

```bash
cat ~/.openclaw/workspace/skills/insight-curator/SKILL.md | head -10
```

应看到类似输出：
```yaml
---
name: insight-curator
description: >-
  Run the Insight Curator 6-stage RSS pipeline...
metadata: {"openclaw":{"emoji":"📰",...}}
---
```

### 2.3 确认 Wrapper 脚本可执行

安装脚本已自动设置执行权限。如需手动确认：

```bash
ls -la ~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh
```

### 2.4 Wrapper 脚本工作原理

```
run_pipeline.sh
    │
    ├─ source ~/.insight-curator.env     # 加载环境变量
    ├─ cd <项目根目录>                     # 切换到项目
    ├─ source .venv/bin/activate          # 激活虚拟环境
    ├─ python main.py "$@"               # 执行流水线（透传所有参数）
    │
    └─ (如果是 --run 且成功)
        └─ 读取 Daily_Brief_YYYY-MM-DD.md
        └─ 去掉 YAML frontmatter
        └─ 输出简报内容到 stdout → OpenClaw → 用户频道
```

---

## Step 3：验证 Skill

### 3.1 本地验证（不经过 OpenClaw）

```bash
# 试运行（不写入 Obsidian）
~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh --run --dry-run

# 检查状态
~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh --status

# 查看打分标准
~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh --show-criteria
```

### 3.2 通过 OpenClaw 验证

在任意已连接的频道（Telegram/Slack 等）中向 Agent 发送：

```
执行今日简报 --dry-run
```

Agent 应识别 `insight-curator` Skill 并执行试运行。

---

## Step 4：配置定时任务 (Cron)

通过 OpenClaw 的 Cron 系统实现每日自动执行并推送到指定频道。

### 4.1 Cron 配置文件

编辑 `~/.openclaw/cron/jobs.json`，在 `jobs` 数组中新增一个 Job：

```json
{
  "id": "自动生成或手动指定 UUID",
  "agentId": "main",
  "sessionKey": "agent:main:telegram:direct:<你的 Telegram ID>",
  "name": "Insight Curator Daily Brief",
  "enabled": true,
  "createdAtMs": 1775400000000,
  "updatedAtMs": 1775400000000,
  "schedule": {
    "expr": "0 8 * * *",
    "kind": "cron"
  },
  "sessionTarget": "isolated",
  "wakeMode": "now",
  "payload": {
    "kind": "agentTurn",
    "message": "执行 Insight Curator 每日简报。运行 `~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh --run`，完成后将简报内容用中文返回。如果失败，返回错误信息和排查建议。",
    "model": "default",
    "timeoutSeconds": 600
  },
  "delivery": {
    "mode": "announce",
    "to": "<你的 Telegram ID>",
    "channel": "telegram"
  },
  "state": {}
}
```

### 4.2 Cron 字段说明

| 字段 | 说明 | 示例 |
|------|------|------|
| `id` | 唯一 ID，UUID 格式 | `"a1b2c3d4-..."` |
| `agentId` | 执行的 Agent | `"main"` |
| `sessionKey` | 会话标识 | `"agent:main:telegram:direct:7747565482"` |
| `name` | 显示名称 | `"Insight Curator Daily Brief"` |
| `enabled` | 是否启用 | `true` / `false` |
| `schedule.expr` | Cron 表达式（5 段） | `"0 8 * * *"` = 每天 08:00 |
| `schedule.kind` | 固定为 `"cron"` | `"cron"` |
| `sessionTarget` | `"isolated"` = 独立会话 | `"isolated"` |
| `payload.message` | 发给 Agent 的指令 | 包含完整脚本路径 |
| `payload.timeoutSeconds` | 超时秒数（流水线需 2-5 分钟） | `600` |
| `delivery.mode` | `"announce"` = 执行后推送结果 | `"announce"` |
| `delivery.channel` | 推送渠道 | `"telegram"` / `"discord"` / `"slack"` |
| `delivery.to` | 目标 ID（用户/频道/群组） | Telegram 用户 ID 或 Discord 频道 ID |

### 4.3 常见 Cron 表达式

| 表达式 | 含义 |
|--------|------|
| `0 8 * * *` | 每天早上 8:00 |
| `0 8 * * 1-5` | 工作日早上 8:00 |
| `0 8,20 * * *` | 每天 8:00 和 20:00（一天两次） |
| `0 22 * * *` | 每天晚上 22:00 |

### 4.4 多频道投递

如需同时投递到 Telegram 和 Discord，创建两个独立的 Job，各自配置不同的 `delivery.channel` 和 `delivery.to`。

---

## 使用方式

配置完成后，你可以通过以下方式触发流水线：

### 消息触发（任意频道）

| 你发送的消息 | 效果 |
|-------------|------|
| `执行今日简报` | 运行完整流水线 |
| `run my daily brief` | 同上（英文） |
| `执行今日简报 --dry-run` | 试运行，不写入 Obsidian |
| `执行今日简报 --force` | 强制重新生成（覆盖已有简报） |
| `简报状态` | 查看上次运行状态 |
| `显示打分标准` | 查看当前评分标准 |
| `回滚打分标准到 20260405_080000` | 回滚到历史版本 |

### Cron 自动触发

按 [Step 4](#step-4配置定时任务-cron) 配置后，系统每天定时执行并将简报推送到指定频道。

### 输出格式

简报使用金字塔结构，全中文输出（技术术语保留英文）：

```
🔝 塔尖 — 2-3 条跨文章核心洞察
   ↓
🎯 塔腰 — 按主题聚类的文章，含评分和关键观点
   ↓
📝 塔基 — 可勾选的行动项（Obsidian checkbox）
```

---

## 高级配置

### LLM Provider 切换

默认使用 Claude，可切换为 OpenAI 兼容 API：

```bash
# ~/.insight-curator.env
export INSIGHT_LLM_PROVIDER=openai
export INSIGHT_OPENAI_API_KEY=sk-your-key
export INSIGHT_OPENAI_BASE_URL=https://qianfan.baidubce.com/v2
export INSIGHT_OPENAI_MODEL=ernie-4.0
```

支持任何兼容 OpenAI Chat Completions API 的端点（百度千帆、Azure OpenAI、vLLM、Ollama 等）。

### 直连 RSS 模式

如果不使用 FreshRSS 的 Google Reader API，可直接使用 RSS Feed URL：

```bash
# URL 中包含 ? 查询参数时自动启用直连模式，无需 USER/TOKEN
export INSIGHT_FRESHRSS_URL=http://rss.example.com/i/?a=rss&rid=xxx&user=xxx&token=xxx&hours=168
```

### 自我进化

开启后，系统从 Obsidian 中的阅读反馈（勾选/高亮/标签）学习偏好，自动调整评分标准：

```bash
export INSIGHT_ENABLE_EVOLUTION=true
```

或在消息中指定：
```
执行今日简报 --enable-evolution
```

### 关键词与来源权重

编辑 `<项目根>/config/keywords.json` 自定义：
- `keywords.*` — 粗筛关键词（命中任一则保留）
- `sources.bonus` — 高质量来源加分（如 `"qbitai.com": 5`）
- `sources.penalty` — 低质量来源扣分（如 `"supertechfans.com": 12`）

---

## 故障排查

| 现象 | 原因 | 解决方案 |
|------|------|---------|
| Agent 不识别 Skill | SKILL.md 路径或格式错误 | 确认 `~/.openclaw/workspace/skills/insight-curator/SKILL.md` 存在且 YAML frontmatter 有效 |
| `command not found: python` | OpenClaw 环境无 Python | 确认 wrapper 脚本中 `source .venv/bin/activate` 路径正确 |
| `~/.insight-curator.env: No such file` | 环境变量文件未创建 | `cp ~/.insight-curator.env.example ~/.insight-curator.env` 并填入实际值 |
| `Missing required environment variables` | `.env` 或 `~/.insight-curator.env` 缺少必需变量 | 对照 [Step 1.2](#12-编辑配置) 检查所有必需项 |
| `FreshRSS 404` | Google Reader API URL 拼接错误 | 使用直连 RSS URL 模式（URL 含 `?` 参数） |
| `Pipeline is already running` | 上次运行未正常退出 | 删除 `memory/.pipeline.lock` |
| `Today's brief already exists` | 今日简报已生成 | 消息中加 `--force` 或在 Cron payload 中加 `--force` |
| Cron 不触发 | `enabled: false` 或表达式错误 | 检查 `jobs.json` 中 `enabled` 字段和 `schedule.expr` |
| Cron 超时 | 流水线执行超过 timeoutSeconds | 调大 `payload.timeoutSeconds`（建议 600-900） |
| 简报未推送到频道 | `delivery.to` 配置错误 | 确认 `delivery.channel` 和 `delivery.to` 与实际频道匹配 |

---

## 文件清单

```
项目仓库 (版本控制 — 源文件)
~/code/AgentFactory/Insight_Curator_Orchestrator/
├── deploy/openclaw/                       # OpenClaw 部署文件
│   ├── insight-curator/                   #   Skill 源文件（文件夹名 = skill name）
│   │   ├── SKILL.md                       #     Skill 元数据 + Agent 使用说明
│   │   └── scripts/run_pipeline.sh        #     Wrapper: 加载环境 → 激活 venv → 执行 main.py
│   ├── insight-curator.env.example        #   环境变量模板
│   └── install.sh                         #   一键安装脚本
├── docs/OPENCLAW_SETUP.md                 # 本文档
├── main.py                                # CLI 入口
├── .env                                   # 本地开发环境变量（无 export，不提交）
└── config/keywords.json                   # 关键词 + 来源权重配置

运行时路径 (由 install.sh 部署)
~/.openclaw/workspace/skills/insight-curator/
├── SKILL.md                               # ← deploy/openclaw/insight-curator/SKILL.md
└── scripts/
    └── run_pipeline.sh                    # ← deploy/openclaw/insight-curator/scripts/run_pipeline.sh

~/.insight-curator.env.example             # ← deploy/openclaw/insight-curator.env.example
~/.insight-curator.env                     # 用户实际配置（含密钥，chmod 600）

~/.openclaw/cron/
└── jobs.json                              # 定时任务配置
```
