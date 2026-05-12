---
name: evaluator
description: Score articles semantically using Claude API based on dynamic criteria. Use when the user wants to evaluate article quality and relevance for their interests.
---

# Semantic Evaluator

Scores articles using Claude API based on dynamic, evolving criteria.

## Features

- Resonance score: How well does it align with current interests?
- Novelty score: How new/unique is the information?
- Structured output using tool use for reliable parsing
- Concurrent API calls for performance

## Usage

### Score Articles

```python
from src.evaluator.semantic_score import Evaluator

evaluator = Evaluator(state_manager)
scored_articles = await evaluator.score_batch(articles)

# Select top articles
top_articles = evaluator.select_top_k(
    scored_articles,
    k=10,
    min_score=70
)
```

### Custom Scoring Criteria

Scoring criteria is loaded dynamically from state manager, allowing it to evolve based on feedback:

```python
# Update criteria based on user preferences
state_manager.update_scoring_criteria("""
Prioritize articles about:
- Agentic AI and autonomous systems
- Novel ML architectures
- Engineering productivity tools

Avoid:
- Generic AI news
- Marketing content
"""))
```

## Configuration

Scoring criteria is stored in `config/scoring_criteria.md` and loaded by the state manager.

Required environment variables:

- `ANTHROPIC_API_KEY`: Claude API key

## Output

Returns `ScoredArticle` objects with:

- `article`: Original article
- `score`: ArticleScore with resonance/novelty scores (0-100)
- `total_score`: Weighted average (60% resonance + 40% novelty)

## Scoring Dimensions

### Resonance Score (60% weight)

How well does this article align with your current focus areas and interests?

### Novelty Score (40% weight)

How new, unique, or surprising is the information?

## See Also

- [State Manager](../../src/state/manager.py) - Dynamic criteria management
- [Pyramid Skill](../pyramid/) - Next pipeline stage
