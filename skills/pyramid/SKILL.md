---
name: pyramid
description: Generate pyramid-style daily briefs from scored articles. Use when the user wants to create structured, actionable summaries of curated articles.
---

# Pyramid Synthesizer

Generates structured daily briefs following the pyramid principle: core conclusions first, then supporting details.

## Features

- Pyramid principle structure: Tower-top → Tower-waist → Tower-base
- Actionable insights rather than just summaries
- Markdown formatting for Obsidian
- Claude-powered synthesis

## Usage

### Generate Brief

```python
from src.pyramid.generate_brief import PyramidGenerator

generator = PyramidGenerator()
brief = await generator.generate(scored_articles, include_full_content=False)
```

### Write to Obsidian

The pipeline automatically writes the brief to your Obsidian vault:

```
~/Documents/ObsidianVault/Agent_Inbox/Daily_Brief_2026-03-29.md
```

## Brief Structure

### 🔝 塔尖 (Tower Top - Core Conclusions)

2-3 key insights that emerge from the day's articles.

### 🎯 塔腰 (Tower Waist - Thematic Clusters)

Articles grouped by theme with:
- Title and link
- Quality scores
- Key points

### 📝 塔基 (Tower Base - Action Items)

Concrete next steps:
- Tools to investigate
- Topics to follow up
- Actions to take

## Templates

Customize the brief template in `templates/pyramid_brief.md`.

## Configuration

Required environment variables:

- `ANTHROPIC_API_KEY`: Claude API key
- `INSIGHT_OBSIDIAN_ROOT`: Path to Obsidian vault

## See Also

- [Evaluator Skill](../evaluator/) - Previous pipeline stage
- [Obsidian IO](../../src/utils/obsidian_io.py) - Output handling
