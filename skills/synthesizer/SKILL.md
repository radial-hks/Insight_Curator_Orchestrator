---
name: synthesizer
description: Synthesize dynamic scoring prompts from mined preferences. Use when the user wants to update the evaluation criteria based on evolving interests.
---

# Dynamic Prompt Synthesizer

Synthesizes updated scoring prompts from preference mining results.

## Features

- Generate refined scoring criteria
- Incorporate user feedback into prompts
- Maintain consistency with existing criteria
- Version control for criteria evolution

## Usage

```python
from src.synthesizer.synthesize_prompt import PromptSynthesizer

synthesizer = PromptSynthesizer()
new_prompt = await synthesizer.synthesize(preferences, current_criteria)
```

## Output

Returns updated scoring prompt that can be loaded by the state manager.

## See Also

- [Miner Skill](../miner/) - Previous stage for preference extraction
- [Evaluator Skill](../evaluator/) - Uses the synthesized prompts
