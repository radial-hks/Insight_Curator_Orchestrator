"""Obsidian I/O utilities for Insight Curator.

Handles atomic file writes to Obsidian vault.
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional


class ObsidianIO:
    """Handles file operations for Obsidian vault."""

    def __init__(self, vault_path: Optional[Path] = None):
        """
        Initialize Obsidian I/O.

        Args:
            vault_path: Path to Obsidian vault root (defaults to env var)
        """
        if vault_path is None:
            vault_root = os.environ.get("INSIGHT_OBSIDIAN_ROOT")
            if not vault_root:
                raise ValueError("INSIGHT_OBSIDIAN_ROOT environment variable not set")
            vault_path = Path(vault_root).expanduser()

        self.vault_path = Path(vault_path)

        # Create inbox directory
        self.inbox_path = self.vault_path / "Agent_Inbox"
        self.inbox_path.mkdir(parents=True, exist_ok=True)

    def atomic_write(self, filename: str, content: str) -> Path:
        """
        Write file atomically using temp file + rename.

        Args:
            filename: Target filename
            content: File content

        Returns:
            Path to written file
        """
        target_path = self.inbox_path / filename

        # Create temp file in same directory (ensures same filesystem)
        fd, temp_path = tempfile.mkstemp(
            suffix=".md", dir=self.inbox_path, prefix=f".tmp_{Path(filename).stem}"
        )

        try:
            # Write to temp file
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)

            # Atomic rename
            os.rename(temp_path, target_path)

            return target_path

        except Exception:
            # Cleanup temp file on failure
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    def create_daily_brief(self, content: str, date: Optional[datetime] = None) -> Path:
        """
        Create daily brief with proper metadata.

        Args:
            content: Brief content
            date: Date for filename (defaults to today)

        Returns:
            Path to created file
        """
        if date is None:
            date = datetime.now()

        # Generate filename
        date_str = date.strftime("%Y-%m-%d")
        filename = f"Daily_Brief_{date_str}.md"

        # Add frontmatter
        full_content = f"""---
created: {datetime.now().isoformat()}
date: {date_str}
tags: [daily-brief, ai-curated, insight-curator]
generated_by: Insight Curator Agent
---

{content}
"""
        return self.atomic_write(Path(filename), full_content)

    def read_file(self, filename: str) -> Optional[str]:
        """
        Read file from inbox.

        Args:
            filename: Filename to read

        Returns:
            File content or None if not found
        """
        path = self.inbox_path / filename

        if not path.exists():
            return None

        return path.read_text(encoding="utf-8")

    def list_files(self, pattern: str = "*.md") -> list[Path]:
        """
        List files in inbox matching pattern.

        Args:
            pattern: Glob pattern to match

        Returns:
            List of matching file paths
        """
        return list(self.inbox_path.glob(pattern))
