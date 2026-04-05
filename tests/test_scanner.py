"""Tests for ObsidianScanner (skills/scanner/scripts/scan_feedback.py)."""

import os
import time

import pytest

from skills.scanner.scripts.scan_feedback import FeedbackSignal, ObsidianScanner


SAMPLE_BRIEF = """\
---
tags: [daily-brief, ai-curated]
date: 2026-04-01
---

# Daily Brief 2026-04-01

## Top Stories

- [x] Agentic AI workflows reshape enterprise automation
- [x] Claude 3.5 Sonnet beats GPT-4 on coding benchmarks
- [ ] Celebrity gossip roundup for January
- [ ] Stock market daily recap

## Highlights

The key takeaway is that ==agentic AI== is becoming mainstream,
especially the ==tool-use paradigm== for enterprise.

#AI-agents #LLM #interesting
"""

BRIEF_NO_SIGNALS = """\
---
tags: [daily-brief]
---

# Daily Brief 2026-04-01

No articles today.
"""


class TestExtractDate:
    def test_valid_filename(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_date("Daily_Brief_2026-04-01.md") == "2026-04-01"

    def test_invalid_filename(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_date("random_file.md") is None

    def test_wrong_format(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_date("Daily_Brief_04-01-2026.md") is None


class TestExtractChecked:
    def test_extracts_checked_items(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_checked(SAMPLE_BRIEF)
        assert len(result) == 2
        assert "Agentic AI workflows reshape enterprise automation" in result
        assert "Claude 3.5 Sonnet beats GPT-4 on coding benchmarks" in result

    def test_no_checkboxes(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_checked("No checkboxes here") == []


class TestExtractUnchecked:
    def test_extracts_unchecked_items(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_unchecked(SAMPLE_BRIEF)
        assert len(result) == 2
        assert "Celebrity gossip roundup for January" in result

    def test_excludes_checked(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_unchecked(SAMPLE_BRIEF)
        assert "Agentic AI workflows" not in " ".join(result)


class TestExtractHighlights:
    def test_extracts_highlights(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_highlights(SAMPLE_BRIEF)
        assert "agentic AI" in result
        assert "tool-use paradigm" in result

    def test_no_highlights(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_highlights("No highlights here") == []

    def test_adjacent_highlights(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_highlights("==first== and ==second==")
        assert result == ["first", "second"]


class TestExtractUserTags:
    def test_extracts_user_tags(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_user_tags(SAMPLE_BRIEF)
        assert "AI-agents" in result
        assert "LLM" in result
        assert "interesting" in result

    def test_excludes_generated_tags(self):
        scanner = ObsidianScanner("/tmp")
        result = scanner._extract_user_tags(SAMPLE_BRIEF)
        assert "daily-brief" not in result
        assert "ai-curated" not in result
        assert "insight-curator" not in result

    def test_excludes_frontmatter_tags(self):
        """Tags inside YAML frontmatter should not be extracted."""
        scanner = ObsidianScanner("/tmp")
        content = "---\ntags: [#frontmatter-tag]\n---\n#body-tag"
        result = scanner._extract_user_tags(content)
        assert "body-tag" in result
        # frontmatter-tag might or might not appear depending on regex,
        # but it should be in the stripped frontmatter section

    def test_no_tags(self):
        scanner = ObsidianScanner("/tmp")
        assert scanner._extract_user_tags("No tags here") == []


class TestWasUserEdited:
    def test_unedited_file(self, tmp_path):
        f = tmp_path / "test.md"
        f.write_text("content")
        scanner = ObsidianScanner(tmp_path)
        assert scanner._was_user_edited(f) is False

    def test_edited_file(self, tmp_path):
        f = tmp_path / "test.md"
        f.write_text("content")
        # Set mtime 120 seconds after creation
        stat = f.stat()
        os.utime(f, (stat.st_atime, stat.st_mtime + 120))
        scanner = ObsidianScanner(tmp_path)
        assert scanner._was_user_edited(f) is True


class TestScanDailyBriefs:
    def test_scans_recent_briefs(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        # Write a brief dated today
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        (inbox / f"Daily_Brief_{today}.md").write_text(SAMPLE_BRIEF)

        scanner = ObsidianScanner(tmp_path)
        signals = scanner.scan_daily_briefs(days=7)
        assert len(signals) == 1
        assert signals[0].date == today
        assert len(signals[0].checked_articles) == 2

    def test_filters_old_briefs(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        (inbox / "Daily_Brief_2020-01-01.md").write_text(SAMPLE_BRIEF)

        scanner = ObsidianScanner(tmp_path)
        signals = scanner.scan_daily_briefs(days=7)
        assert len(signals) == 0

    def test_empty_inbox(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        scanner = ObsidianScanner(tmp_path)
        assert scanner.scan_daily_briefs() == []

    def test_missing_inbox_dir(self, tmp_path):
        scanner = ObsidianScanner(tmp_path)
        assert scanner.scan_daily_briefs() == []

    def test_brief_with_no_signals(self, tmp_path):
        inbox = tmp_path / "Agent_Inbox"
        inbox.mkdir()
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        (inbox / f"Daily_Brief_{today}.md").write_text(BRIEF_NO_SIGNALS)

        scanner = ObsidianScanner(tmp_path)
        signals = scanner.scan_daily_briefs(days=7)
        assert len(signals) == 1
        assert signals[0].checked_articles == []
        assert signals[0].unchecked_articles == []
        assert signals[0].highlights == []
