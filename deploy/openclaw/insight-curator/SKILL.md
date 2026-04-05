---
name: insight-curator
description: 
  Run the Insight Curator 6-stage RSS pipeline (collect, triage, score,
  deep-read, synthesize, archive) to produce a daily intelligence brief.
  Also supports querying pipeline status and managing scoring criteria.
  Use when the user wants their daily RSS brief, asks about pipeline status,
  or wants to manage scoring criteria.
metadata: {"openclaw":{"emoji":"📰","requires":{"anyBins":["python3"]},"os":["darwin","linux"]}}
---

# Insight Curator

6-stage RSS curation pipeline: Collection → Triage → Scoring → Deep Read → Brief → Archive.

## When to use

Activate this skill when the user:
- Wants to run their daily RSS brief ("run my daily brief" / "执行今日简报")
- Asks about pipeline status ("pipeline status" / "简报状态")
- Wants to view or manage scoring criteria ("show criteria" / "显示打分标准")
- Asks to rollback scoring criteria to a previous version

## Entrypoint

All commands go through the wrapper script:

```bash
SCRIPT=~/.openclaw/workspace/skills/insight-curator/scripts/run_pipeline.sh
```

## Commands

### Run the full pipeline (daily brief)

```bash
$SCRIPT --run
```

This runs the complete 6-stage pipeline and outputs the generated brief to stdout.

Useful variants:

```bash
$SCRIPT --run --dry-run            # Trial run (no Obsidian write)
$SCRIPT --run --force              # Force re-run even if today's brief exists
$SCRIPT --run --enable-evolution   # Enable self-evolution from reading feedback
$SCRIPT --run --batch-size 30      # Fetch fewer articles
$SCRIPT --run --top-k 5            # Select only top 5
$SCRIPT --run --min-score 70       # Higher quality threshold
```

### Check pipeline status

```bash
$SCRIPT --status
```

Shows the last pipeline run: ID, status, timestamps, article counts, errors.

### View current scoring criteria

```bash
$SCRIPT --show-criteria
```

Prints the current scoring prompt that Claude uses to evaluate articles.

### Rollback scoring criteria

```bash
$SCRIPT --rollback-criteria 20260405_080000
```

Rolls back to a previous version. The script will list available versions if the specified one is not found.

## Output handling

- For `--run`: the script prints the generated brief after `--- Generated Brief ---`. Relay everything after that marker to the user as the daily brief.
- For `--status`, `--show-criteria`: output goes directly to stdout. Relay as-is.
- For `--dry-run`: the brief is printed but NOT written to Obsidian.

## Timeout

The full pipeline involves multiple Claude API calls and may take 2-5 minutes. Set timeout to at least 600 seconds.

## Configuration

Environment variables are loaded from `~/.insight-curator.env`. Required:
- `INSIGHT_FRESHRSS_URL` — FreshRSS API endpoint or direct RSS URL (含 `?` 参数时自动启用直连模式)
- `INSIGHT_OBSIDIAN_ROOT` — Path to Obsidian vault
- `INSIGHT_LLM_PROVIDER` — LLM provider: `claude` (default) or `openai`
- `ANTHROPIC_API_KEY` — Claude API key (when provider=claude)
- `INSIGHT_OPENAI_API_KEY` — OpenAI API key (when provider=openai)

Optional (only needed in Google Reader API mode):
- `INSIGHT_FRESHRSS_USER` — FreshRSS username
- `INSIGHT_FRESHRSS_TOKEN` — FreshRSS API token

Full setup guide: `<project>/docs/OPENCLAW_SETUP.md`

## Notes

- The pipeline has a file lock to prevent concurrent runs. If you get "Pipeline is already running", wait for the current run to finish.
- "Today's brief already exists" means the daily brief was already generated. Use `--force` to re-run.
- The pipeline writes the brief to `$INSIGHT_OBSIDIAN_ROOT/Agent_Inbox/Daily_Brief_YYYY-MM-DD.md`.
