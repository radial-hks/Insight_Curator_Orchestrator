#!/usr/bin/env python3
"""Obsidian State Scanner - Detects user feedback signals.

Scans Daily Brief files in the Obsidian vault's Agent_Inbox/ directory
and detects user interaction signals: checkbox status, highlights,
added tags, and file modification.
"""

import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional


@dataclass
class FeedbackSignal:
    """Represents user feedback signals extracted from a Daily Brief."""

    date: str  # Brief date (YYYY-MM-DD)
    checked_articles: list[str] = field(default_factory=list)
    unchecked_articles: list[str] = field(default_factory=list)
    highlights: list[str] = field(default_factory=list)
    user_tags: list[str] = field(default_factory=list)
    was_edited: bool = False


class ObsidianScanner:
    """Scans Obsidian vault for feedback signals."""

    GENERATED_TAGS = frozenset({"daily-brief", "ai-curated", "insight-curator"})

    def __init__(self, obsidian_root: Path):
        self.obsidian_root = Path(obsidian_root)
        self.agent_inbox = self.obsidian_root / "Agent_Inbox"

    def scan_daily_briefs(self, days: int = 7) -> list[FeedbackSignal]:
        """Scan recent daily briefs for feedback signals."""
        if not self.agent_inbox.is_dir():
            return []

        signals = []
        cutoff = datetime.now() - timedelta(days=days)

        for brief_file in sorted(self.agent_inbox.glob("Daily_Brief_*.md")):
            date_str = self._extract_date(brief_file.name)
            if not date_str:
                continue

            try:
                brief_date = datetime.strptime(date_str, "%Y-%m-%d")
                if brief_date < cutoff:
                    continue
            except ValueError:
                continue

            content = brief_file.read_text(encoding="utf-8")

            signal = FeedbackSignal(
                date=date_str,
                checked_articles=self._extract_checked(content),
                unchecked_articles=self._extract_unchecked(content),
                highlights=self._extract_highlights(content),
                user_tags=self._extract_user_tags(content),
                was_edited=self._was_user_edited(brief_file),
            )
            signals.append(signal)

        return signals

    def _extract_date(self, filename: str) -> Optional[str]:
        """Extract date from 'Daily_Brief_YYYY-MM-DD.md'."""
        match = re.search(r"Daily_Brief_(\d{4}-\d{2}-\d{2})\.md", filename)
        return match.group(1) if match else None

    def _extract_checked(self, content: str) -> list[str]:
        """Extract titles of checked items: - [x] ..."""
        return re.findall(r"- \[x\]\s+(.+)", content)

    def _extract_unchecked(self, content: str) -> list[str]:
        """Extract titles of unchecked items: - [ ] ..."""
        return re.findall(r"- \[ \]\s+(.+)", content)

    def _extract_highlights(self, content: str) -> list[str]:
        """Extract ==highlighted text==."""
        return re.findall(r"==([^=]+)==", content)

    def _extract_user_tags(self, content: str) -> list[str]:
        """Extract user-added #tags (excluding YAML frontmatter tags)."""
        body = content
        if content.startswith("---"):
            end = content.find("---", 3)
            if end != -1:
                body = content[end + 3 :]

        tags = re.findall(r"(?<!\w)#(\w[\w-]*)", body)
        return [t for t in tags if t.lower() not in self.GENERATED_TAGS]

    def _was_user_edited(self, file_path: Path) -> bool:
        """Check if file was modified after creation (>60s gap)."""
        stat = file_path.stat()
        try:
            ctime = stat.st_birthtime  # macOS
        except AttributeError:
            ctime = stat.st_ctime
        return (stat.st_mtime - ctime) > 60


def main():
    """Run scanner standalone."""
    obsidian_root = os.environ.get("INSIGHT_OBSIDIAN_ROOT")

    if not obsidian_root:
        print("Set INSIGHT_OBSIDIAN_ROOT environment variable")
        return

    scanner = ObsidianScanner(Path(obsidian_root))
    signals = scanner.scan_daily_briefs(days=7)

    print(f"Scanned Agent_Inbox — found {len(signals)} daily brief(s)\n")
    for sig in signals:
        print(f"  [{sig.date}]  ✓{len(sig.checked_articles)}  "
              f"✗{len(sig.unchecked_articles)}  "
              f"highlights={len(sig.highlights)}  "
              f"tags={sig.user_tags}  "
              f"edited={sig.was_edited}")


if __name__ == "__main__":
    main()
