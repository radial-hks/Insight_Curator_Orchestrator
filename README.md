# Insight Curator

智能信息策展系统 - 6 阶段自动化流水线，从 RSS 收集到 Obsidian 知识沉淀。

## 项目概述

Insight Curator 是一个智能信息策展系统，实现从信息收集到知识沉淀的全链路自动化：

- **6 阶段流水线**：收集 → 粗筛 → 打分 → 挖掘 → 精读 → 沉淀
- **混合模型策略**：本地模型做粗筛，云端模型 (Claude) 做深度分析
- **自我进化能力**：从用户阅读反馈中挖掘偏好，动态调整打分标准
- **金字塔简报**：按照金字塔原理生成结构化日报

## 架构设计

本项目采用**混合架构**：

- **核心实现** (`src/`)：Python 模块，提供可测试、可复用的核心逻辑
- **OpenClaw Skill** (`skills/`)：标准化的调用接口，符合 OpenClaw 规范

这种设计既保证了代码质量，又方便集成到 OpenClaw 生态。

## 项目结构

```
Insight_Curator_Orchestrator/
├── src/                      # 核心Python模块
│   ├── skills/              # 功能模块
│   │   ├── collector.py     # RSS 收集
│   │   ├── evaluator.py     # 语义打分
│   │   └── pyramid.py       # 简报生成
│   ├── models/              # 模型客户端
│   ├── state/               # 状态管理
│   ├── utils/               # 工具函数
│   └── orchestrator.py      # 主控编排
│
├── skills/                   # OpenClaw Skills
│   └── insight-pipeline/    # 主 Skill
│       ├── SKILL.md         # Skill 定义
│       ├── scripts/         # 可执行脚本
│       │   └── run_pipeline.py
│       └── references/      # 参考文档
│           └── architecture.md
│
├── config/                  # 配置文件
├── memory/                  # 持久化状态
├── logs/                    # 日志
├── main.py                  # CLI 入口
└── README.md
```

## 核心功能

### 阶段 1: 收集 (Collection)
- 从 FreshRSS 增量拉取 RSS 文章
- 支持游标管理，避免重复拉取

### 阶段 2: 粗筛 (Triage)
- Phase 1: 关键词过滤
- Phase 2: 本地模型粗筛（计划中）

### 阶段 3: 打分 (Evaluation)
- 使用 Claude API 进行语义打分
- 评分维度：共鸣度 (Resonance) + 新颖度 (Novelty)
- 动态打分标准（支持自我进化）

### 阶段 4: 挖掘 (Mining)
- Phase 2 功能：从 Obsidian 反馈中挖掘偏好

### 阶段 5: 精读 (Deep Read)
- Phase 2 功能：使用 OpenClaw 浏览器抓取全文
- Phase 1 使用 RSS 摘要作为 fallback

### 阶段 6: 沉淀 (Synthesis)
- 生成金字塔结构简报
- 原子写入 Obsidian vault

## 输出示例

生成的日报结构：

```markdown
# 📊 Daily Brief - 2026-03-29

## 🔝 塔尖 (Core Conclusions)
- Agent 编排框架正在从对话式向状态图演进
- 本地 LLM 粗筛 + 云端深度分析成为成本优化范式

## 🎯 塔腰 (Thematic Clusters)
### Agent 编排
- [LangGraph vs AutoGen 对比](url) - 打分 95
- [多 Agent 协作模式](url) - 打分 88

## 📝 塔基 (Action Items)
- [ ] 尝试 LangGraph 实现 pipeline
- [ ] 测试 Ollama Qwen2.5 在 M4 上的性能
```

## 开发阶段

### Phase 1 (当前): MVP
- ✅ RSS 收集
- ✅ 关键词过滤
- ✅ Claude API 打分
- ✅ 金字塔简报生成
- ✅ Obsidian 写入

### Phase 2 (计划中): 完整功能
- ⏳ 本地模型粗筛 (omlx/Qwen)
- ⏳ 自我进化闭环
- ⏳ 浏览器全文抓取 (OpenClaw)

### Phase 3 (计划中): OpenClaw 集成
- ⏳ 迁移到 OpenClaw 生态
- ⏳ Telegram 交互命令
- ⏳ 定时调度

## 配置说明

### 关键词配置

`config/keywords.json` 定义了过滤关键词：

```json
{
  "keywords": {
    "tech": ["AI", "LLM", "Agent", "架构", "分布式"],
    "low_signal": ["世界杯", "八卦", "明星"],
    "research": ["论文", "研究", "实验"],
    "tooling": ["工具", "SDK", "API", "开源"]
  }
}
```

### 打分标准

初始打分标准存储在 `memory/scoring_criteria.md`，会在 Phase 2 实现自我进化后动态更新。

## 故障排查

### 常见问题

**Q: 提示找不到环境变量**
A: 确保 `.env` 文件存在且已填入所有必需配置

**Q: FreshRSS 连接失败**
A: 检查 URL、用户名和 API Token 是否正确

**Q: Claude API 报错**
A: 检查 API Key 是否有效，是否有足够额度

**Q: Obsidian 写入失败**
A: 检查 `INSIGHT_OBSIDIAN_ROOT` 路径是否正确

## 技术栈

- **Python 3.10+**
- **Anthropic SDK** (Claude API)
- **Pydantic** (数据验证)
- **python-dotenv** (环境变量)
- **FreshRSS** (RSS 聚合)

## 许可证

MIT License

## 参考资料

- [设计文档](./Insight_Curator_Orchestrator.md)
- [OpenClaw 文档](https://github.com/openclaw/openclaw)
- [Claude API 文档](https://docs.anthropic.com/)
