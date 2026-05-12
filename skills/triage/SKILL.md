---
name: triage
description: Filter articles using keywords or local LLM. Use when the user wants to pre-filter articles before evaluation to reduce API costs and focus on relevant content.
---

# Local Triage Engine

Filters articles using keyword matching (Phase 1) or local LLM (Phase 2).

## Features

- Keyword-based filtering for fast processing
- Local LLM support for semantic triage (Phase 2)
- Reduces API costs by filtering low-quality articles early

## Usage

### Phase 1: Keyword Filtering

```python
from src.triage.local_triage import TriageEngine

engine = TriageEngine()
filtered_articles = engine.filter_by_keywords(articles, keywords=["AI", "ML", "blockchain"])
```

### Phase 2: Local LLM Triage (Future)

```python
# Coming soon - will use omlx local model
filtered_articles = engine.filter_with_llm(articles)
```

## Configuration

Configure triage criteria in `config/triage_prompt.txt`:

```
Focus on articles about:
- Artificial Intelligence and Machine Learning
- Software Engineering best practices
- Developer tools and productivity
- Emerging technologies

Exclude:
- Marketing content
- Non-technical news
- Clickbait titles
```

## Output

Returns a filtered list of articles that pass triage criteria.

## See Also

- [Collector Skill](../collector/) - Previous pipeline stage
- [Evaluator Skill](../evaluator/) - Next pipeline stage
- [OMLX Releases](https://github.com/jundot/omlx/releases) - Local model deployment
