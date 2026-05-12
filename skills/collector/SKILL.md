---
name: collector
description: Fetch RSS articles incrementally from FreshRSS. Use when the user wants to collect articles from RSS feeds or fetch the latest articles from configured sources.
---

# FreshRSS Collector

Fetches RSS articles incrementally from FreshRSS using cursor-based tracking.

## Features

- Incremental fetching using timestamp cursor
- Automatic source labeling for known domains
- HTML tag cleaning and text normalization
- Basic authentication support

## Usage

### Fetch New Articles

```python
from src.collector.fetch_rss import Collector

collector = Collector(state_manager)
articles = collector.fetch_incremental(batch_size=50)
```

### Configuration

Configure RSS sources in `config/rss_sources.json`:

```json
{
  "freshrss_url": "https://your-freshrss-instance.com",
  "batch_size": 50
}
```

Required environment variables:

- `INSIGHT_FRESHRSS_URL`: FreshRSS API URL
- `INSIGHT_FRESHRSS_USER`: FreshRSS username
- `INSIGHT_FRESHRSS_TOKEN`: FreshRSS API token

## Output

Returns a list of `Article` objects with:

- `id`: Unique article identifier
- `title`: Article title
- `url`: Article URL
- `summary`: Cleaned summary text
- `timestamp`: Unix timestamp
- `source`: Human-readable source label
- `domain`: Domain name

## Supported Sources

Pre-configured source labels:

- 36氪 (36kr.com)
- 量子位 (qbitai.com)
- InfoQ (infoq.com)
- 少数派 (sspai.com)
- 阮一峰 (ruanyifeng.com)
- OpenAI, Anthropic, Google Blog

## See Also

- [State Manager](../../src/state/manager.py) - Cursor persistence
- [Triage Skill](../triage/) - Next pipeline stage
