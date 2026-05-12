---
name: scanner
description: Scan Obsidian vault for user feedback signals. Use when the user wants to analyze their interaction patterns with curated content.
---

# Obsidian State Scanner

Scans the Obsidian vault to detect user feedback signals and reading patterns.

## Features

- Track which articles are opened/read
- Detect highlight and annotation patterns
- Monitor tag usage and modifications
- Identify high-value content through user behavior

## Usage

```python
from src.scanner.scan_feedback import ObsidianScanner

scanner = ObsidianScanner(obsidian_root)
feedback = scanner.scan_daily_briefs(days=7)
```

## Output

Returns feedback signals including:

- Articles marked as "read"
- Highlighted sections
- Added tags or notes
- Follow-up actions taken

## See Also

- [Miner Skill](../miner/) - Next stage for preference mining
- [Obsidian IO](../../src/utils/obsidian_io.py) - Obsidian utilities
