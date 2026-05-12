---
name: browser
description: Fetch full article content for deep reading. Use when the user wants to read complete articles rather than RSS summaries.
---

# Browser Executor

Fetches full article content using headless browser for deep reading.

## Features

- Headless browser with stealth mode
- JavaScript rendering for dynamic content
- Readability.js for content extraction
- Rate limiting and retry logic

## Usage

```python
from src.browser.fetch_content import BrowserExecutor

browser = BrowserExecutor()
content = await browser.fetch_article(url)
```

## Configuration

Configure in `.env`:

- `BROWSER_HEADLESS`: Run in headless mode (default: true)
- `BROWSER_TIMEOUT`: Page load timeout in seconds (default: 30)

## Output

Returns extracted article content:

- Title
- Full text
- Author (if detected)
- Publish date (if detected)

## See Also

- [Evaluator Skill](../evaluator/) - Uses content for better scoring
- [Pyramid Skill](../pyramid/) - Uses content for synthesis

## Note

This skill is for Phase 2. Phase 1 uses RSS summaries only.
