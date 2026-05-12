---
name: miner
description: Mine user preferences from feedback signals. Use when the user wants to refine scoring criteria based on their reading behavior.
---

# Preference Miner

Mines user preferences from Obsidian feedback signals to evolve scoring criteria.

## Features

- Analyze highlight patterns to identify high-value topics
- Detect theme preferences from reading behavior
- Extract topic clusters from user actions
- Generate updated scoring criteria suggestions

## Usage

```python
from src.miner.mine_preferences import PreferenceMiner

miner = PreferenceMiner()
preferences = miner.mine(feedback_signals)
updated_criteria = miner.generate_criteria_update(preferences)
```

## Output

Returns preference insights:

- High-resonance topic keywords
- Preferred content types
- Topics to deprioritize
- Suggested criteria updates

## See Also

- [Scanner Skill](../scanner/) - Previous stage for feedback collection
- [Synthesizer Skill](../synthesizer/) - Next stage for prompt synthesis
