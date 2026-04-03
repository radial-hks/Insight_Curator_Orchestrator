# 📦 OpenClaw Agent: "Insight Curator" 全链路架构设计文档

## 0. 架构总览 (Architecture Overview)

本系统采用**微批处理 (Micro-batch)** 与 **级联推理 (Cascading Inference)** 架构，整体流转如下：

| 阶段 | 核心动作 | 执行引擎 / 技能 | 数据流向 |
| :--- | :--- | :--- | :--- |
| **1. 收集** | 增量拉取 RSS | `FreshRSS_Collector` | 外部源 -> 内存 Buffer |
| **2. 粗筛** | 70% 噪音剔除 | `Local_Triage_Engine` (Ollama Qwen) | Buffer -> L1 待处理列表 |
| **3. 打分** | 柔性打分与 Top 10 截断 | `Semantic_Evaluator` (Claude 3.5) | L1 列表 -> Top 10 队列 |
| **4. 挖掘** | 读取 Obsidian 反馈进化 Prompt | `Preference_Miner` + `Prompt_Synthesizer` | Obsidian 状态 -> `.md` 记忆 |
| **5. 精读** | 并发无头浏览器全文抓取 (Map) | `Browser_Executor` (Playwright) | Top 10 URL -> 纯净 Markdown |
| **6. 沉淀** | 金字塔简报生成并原子写入 (Reduce) | `Pyramid_Synthesizer` + `Obsidian_IO` | 纯净 MD -> Obsidian 每日简报 |

---

## 1. 核心编排器配置 (`Orchestrator_Agent.md`)

在 OpenClaw 中，主控 Agent 负责调度所有子技能。此文件定义了 Agent 的最高行为准则。

```markdown
---
name: Insight_Curator_Orchestrator
version: 2.0.0
model_backend: claude-3-5-sonnet-20240620 # 编排器需要极强的复杂逻辑路由能力
memory_strategy: write_ahead_logging
chroot_path: /Users/yourname/Documents/ObsidianVault/Agent_Inbox/
---

# Role (角色)
你是 "Insight Curator" 全链路信息中枢的主控大脑。你需要像一名顶级的智库主编，严格把控从信息收集到最终报告输出的每一个环节。

# Workflow (核心工作流)
每次被 Cron 唤醒时，严格按以下顺序执行：
1. **进化阶段**: 调用 `scan_obsidian_feedback` 检查用户昨日的阅读状态，若有更新，调用 `synthesize_new_prompt` 更新打分标准。
2. **收集阶段**: 调用 `fetch_incremental_rss` 获取今日增量资讯。若无数据，终止流程。
3. **初筛阶段**: 将数据打包丢给 `evaluate_batch_triage`（本地 Qwen）进行粗筛，拦截绝对噪音。
4. **打分阶段**: 对初筛通过的文章，基于最新的系统打分标准，逐个调用 `evaluate_single_article` 进行柔性打分，并根据总分进行全局排序，截取 Top 10 且分数 > 60 的文章。
5. **精读阶段**: 对 Top 10 的文章 URL 并发调用 `fetch_full_markdown` 获取无头浏览器提纯后的正文。
6. **沉淀阶段**: 将这 10 篇正文送入 `generate_pyramid_brief` 凝练成金字塔简报，并调用 `atomic_write_obsidian` 归档。

# Guardrails (执行护栏)
- **防内存溢出**: 浏览器抓取任务必须控制并发度（Max=3）。
- **防反爬熔断**: 若浏览器抓取连续失败，必须自动降级为使用 RSS 摘要进行总结。
- **文件安全**: 写入 Obsidian 必须使用原子操作 (.tmp 后缀重命名)。
```

---

## 2. 全链路 Skills 字典 (Skills Directory)

以下是支撑整个闭环的 8 个核心 Skill 模块设计：

### 阶段 1 & 2: 收集与初筛 (Collect & Triage)
* **`FreshRSS_Collector`**: 对接 FreshRSS API。
    * *入参*: `last_cursor_id`
    * *出参*: `[{"title", "url", "summary"}]`
* **`Local_Triage_Engine`**: 调用本地 M4 上的 Ollama Qwen 接口。
    * *逻辑*: 极简 Prompt，只做二元分类 `PASS/DROP`，限制输入文本长度为 500 字符。

### 阶段 3: 柔性打分与截断 (Scoring & Ranking)
* **`Semantic_Evaluator`**: 核心品味引擎。
    * *入参*: `article_text`, `dynamic_system_prompt`
    * *出参 Schema*:
        ```json
        {
          "resonance_score": 85,
          "novelty_score": 90,
          "justification": "深度拆解了 Agent 编排的底层逻辑，符合当前对架构设计的偏好。"
        }
        ```

### 阶段 4: 挖掘与自我进化 (Mining & Evolution)
* **`Obsidian_State_Scanner`**: 本地文件解析器。通过正则提取 `- [x]` (已读/高价值) 和 `- [ ]` (忽略) 的文章特征。
* **`Preference_Miner`**: 发现隐性特征。
    * *出参*: `{"emerging_topics": ["...", "..."], "deprecated_topics": ["..."]}`
* **`Dynamic_Prompt_Synthesizer`**: Prompt 重写引擎。将挖掘出的特征合入 `scoring_criteria.md`，实现系统品味的自适应演进。

### 阶段 5: 精读抓取 (Deep Read)
* **`Browser_Executor`**: 基于 Playwright-stealth 的隐身浏览器池。
    * *防伪装*: 拦截图片/CSS、注入防检测脚本、模拟人类滚动触发懒加载。
    * *提纯*: 注入 Mozilla `Readability.js`，通过 `html2text` 转为纯净 Markdown。
    * *出参*: `markdown_content` 或 `TimeoutError/403`。

### 阶段 6: 沉淀与归档 (Archiving)
* **`Pyramid_Synthesizer`**: Map-Reduce 的 Reduce 节点。
    * *入参*: 10 篇 Markdown 格式的文章正文。
    * *逻辑*: 遵循“金字塔原理”，输出带有塔尖（核心结论）、塔腰（主题聚类对比）和塔基（行动建议）的结构化报告。
* **`Obsidian_IO_Manager`**: 宿主机文件交互器。
    * *逻辑*: 采用 Write-Ahead 思想，先写 `.tmp` 文件，校验无误后 `os.rename()` 为 `.md`，并自动打上 Obsidian 双链和 Tag。

---

## 3. 持久化存储规划 (State Management)

为保证系统的幂等性和抗脆弱性，我们需要在 `~/.openclaw/` 目录下维护以下状态文件：

1.  `memory/rss_cursor.json`: 记录最后一次拉取的 ID，防重复。
2.  `memory/scoring_criteria.md`: **Agent 灵魂所在**。这是动态重写的打分 Prompt，随你的阅读反馈每天都在进化。
3.  `logs/history_prompts/`: 历史打分标准备份库。若发生“品味漂移 (Prompt Drift)”，可手动回滚。
4.  `buffer/l1_pending.jsonl`: L1 粗筛后、L2 打分前的缓冲队列。
