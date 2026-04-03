---
name: orchestrator
description: Run the complete Insight Curator pipeline. Use when the user wants to execute the daily briefing workflow from start to finish.
---

# Insight Pipeline Orchestrator

Coordinates the 6-stage information curation pipeline: Collection → Triage → Evaluation → Deep Read → Synthesis → Feedback Loop.

## Features

- Complete pipeline execution
- Stage-by-stage control
- Error handling and recovery
- Progress tracking
- State management

## Usage

### Run Complete Pipeline

```bash
python scripts/run_pipeline.py
```

### Run with Parameters

```bash
python scripts/run_pipeline.py --batch-size 100 --top-k 15 --min-score 70
```

### Run Specific Stage

```bash
# Only collect articles
python scripts/run_pipeline.py --stage collect

# Only evaluate cached articles
python scripts/run_pipeline.py --stage evaluate
```

## Pipeline Stages

### Stage 1: Collection
Fetch incremental RSS articles from FreshRSS.

### Stage 2: Triage (Phase 2)
Filter articles using local LLM or keywords.

### Stage 3: Evaluation
Score articles semantically using Claude API.

### Stage 4: Deep Read (Phase 2)
Fetch full content for high-scoring articles.

### Stage 5: Synthesis
Generate pyramid-style daily brief and write to Obsidian.

### Stage 6: Feedback Loop (Phase 2)
Scan user feedback and refine criteria.

## Configuration

Configure in `config/pipeline.yaml`:

```yaml
pipeline:
  batch_size: 50
  top_k: 10
  min_score: 70

  stages:
    - collect
    - evaluate
    - synthesize
```

Required environment variables:

- `INSIGHT_FRESHRSS_URL`: FreshRSS API URL
- `INSIGHT_FRESHRSS_USER`: FreshRSS username
- `INSIGHT_FRESHRSS_TOKEN`: FreshRSS API token
- `INSIGHT_OBSIDIAN_ROOT`: Path to Obsidian vault
- `ANTHROPIC_API_KEY`: Claude API key

## Output

Generates a daily brief in Obsidian:

```
~/Documents/ObsidianVault/Agent_Inbox/Daily_Brief_YYYY-MM-DD.md
```

## See Also

- [Architecture](references/architecture.md) - Pipeline design details
- [Individual Skills](../) - Component skill documentation
