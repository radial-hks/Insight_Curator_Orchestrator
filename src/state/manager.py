"""State management for Insight Curator pipeline."""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .schemas import PipelineRun, PreferenceSignal, RssCursor


class StateManager:
    """
    Manages persistent state for the Insight Curator pipeline.

    Implements Write-Ahead Logging pattern for safe file operations.
    """

    def __init__(self, memory_path: Path):
        """
        Initialize state manager.

        Args:
            memory_path: Base path for state storage
        """
        self.memory_path = Path(memory_path)
        self.memory_path.mkdir(parents=True, exist_ok=True)

        # Ensure subdirectories exist
        (self.memory_path / "logs" / "pipeline_runs").mkdir(parents=True, exist_ok=True)
        (self.memory_path / "logs" / "history_prompts").mkdir(parents=True, exist_ok=True)
        (self.memory_path / "buffer").mkdir(parents=True, exist_ok=True)

    def _atomic_write(self, path: Path, data: Any) -> None:
        """
        Write data to file atomically using temp file + rename.

        Args:
            path: Target file path
            data: Data to write (will be converted to JSON if not string)
        """
        # Create temp file in same directory (ensures same filesystem)
        fd, temp_path = tempfile.mkstemp(
            suffix=".tmp", dir=path.parent, prefix=f".tmp_{path.stem}"
        )

        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                if isinstance(data, str):
                    f.write(data)
                else:
                    json.dump(data, f, ensure_ascii=False, indent=2)

            # Atomic rename
            os.rename(temp_path, path)

        except Exception:
            # Cleanup temp file on failure
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    def _read_json(self, path: Path) -> Optional[dict]:
        """
        Read JSON file safely.

        Args:
            path: File path to read

        Returns:
            Parsed JSON data or None if file doesn't exist
        """
        if not path.exists():
            return None

        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    # RSS Cursor Management

    def get_rss_cursor(self) -> str:
        """
        Get the last RSS cursor ID.

        Returns:
            Cursor ID string, or "0" if not set
        """
        cursor_file = self.memory_path / "rss_cursor.json"
        data = self._read_json(cursor_file)

        if data:
            return RssCursor(**data).cursor
        return "0"

    def update_rss_cursor(self, cursor: str) -> None:
        """
        Update RSS cursor after successful fetch.

        Args:
            cursor: New cursor ID
        """
        cursor_file = self.memory_path / "rss_cursor.json"
        data = RssCursor(cursor=cursor, updated_at=datetime.now().isoformat())
        self._atomic_write(cursor_file, data.model_dump())

    # Scoring Criteria Management

    def load_scoring_criteria(self) -> str:
        """
        Load the current scoring criteria prompt.

        Returns:
            Scoring criteria markdown content
        """
        criteria_file = self.memory_path / "scoring_criteria.md"

        if not criteria_file.exists():
            # Return default criteria
            return self._default_scoring_criteria()

        return criteria_file.read_text(encoding="utf-8")

    def save_scoring_criteria(self, content: str, version: Optional[str] = None) -> None:
        """
        Save updated scoring criteria with version backup.

        Args:
            content: New scoring criteria content
            version: Optional version string (defaults to current date)
        """
        criteria_file = self.memory_path / "scoring_criteria.md"

        # Save current version
        self._atomic_write(criteria_file, content)

        # Backup to history
        if version is None:
            version = datetime.now().strftime("%Y%m%d_%H%M%S")

        history_file = self.memory_path / "logs" / "history_prompts" / f"criteria_{version}.md"
        self._atomic_write(history_file, content)

    def _default_scoring_criteria(self) -> str:
        """Return default scoring criteria for Phase 1."""
        return """# Scoring Criteria for Article Evaluation

You are scoring articles for a software engineer interested in:

## High-Interest Topics
- AI/ML architectures and patterns
- Distributed systems design
- Developer tooling innovations
- Agent systems and orchestration
- Local LLM optimization

## Scoring Guidelines

Score each article on two dimensions (0-100):

### Resonance Score
How well does this article align with the user's interests?
- 90-100: Directly addresses core interests with actionable insights
- 70-89: Relevant topic with some valuable information
- 50-69: Tangentially related or superficial coverage
- 0-49: Not relevant to user's interests

### Novelty Score
How much new information does this provide?
- 90-100: Breakthrough insights or novel approaches
- 70-89: New perspective on known concepts
- 50-69: Rehash of known ideas with minor updates
- 0-49: Purely repetitive or common knowledge

## Output Format

Provide scores as JSON:
{
  "resonance_score": <int>,
  "novelty_score": <int>,
  "justification": "<brief explanation>"
}
"""

    # Preference History Management

    def append_preference_signal(self, signal: PreferenceSignal) -> None:
        """
        Append a preference signal to history.

        Args:
            signal: Preference signal to record
        """
        history_file = self.memory_path / "preference_history.jsonl"

        with open(history_file, "a", encoding="utf-8") as f:
            f.write(signal.model_dump_json() + "\n")

    def get_recent_preferences(self, limit: int = 10) -> list[PreferenceSignal]:
        """
        Get recent preference signals.

        Args:
            limit: Maximum number of signals to return

        Returns:
            List of recent preference signals
        """
        history_file = self.memory_path / "preference_history.jsonl"

        if not history_file.exists():
            return []

        signals = []
        with open(history_file, "r", encoding="utf-8") as f:
            lines = f.readlines()[-limit:]  # Get last N lines
            for line in lines:
                data = json.loads(line.strip())
                signals.append(PreferenceSignal(**data))

        return signals

    # Pipeline Run Management

    def start_pipeline_run(self) -> PipelineRun:
        """
        Start a new pipeline run record.

        Returns:
            New pipeline run instance
        """
        run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        run = PipelineRun(
            run_id=run_id, started_at=datetime.now().isoformat(), status="running"
        )

        # Save initial record
        run_file = self.memory_path / "logs" / "pipeline_runs" / f"{run_id}.json"
        self._atomic_write(run_file, run.model_dump())

        return run

    def update_pipeline_run(self, run: PipelineRun) -> None:
        """
        Update pipeline run record.

        Args:
            run: Updated pipeline run instance
        """
        run_file = self.memory_path / "logs" / "pipeline_runs" / f"{run.run_id}.json"
        self._atomic_write(run_file, run.model_dump())

    # Buffer Management

    def write_buffer(self, stage: str, data: list[dict]) -> None:
        """
        Write intermediate data to buffer file.

        Args:
            stage: Pipeline stage name (e.g., "l1_pending", "l2_scored")
            data: List of article data
        """
        buffer_file = self.memory_path / "buffer" / f"{stage}.jsonl"

        with open(buffer_file, "w", encoding="utf-8") as f:
            for item in data:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

    def read_buffer(self, stage: str) -> list[dict]:
        """
        Read intermediate data from buffer file.

        Args:
            stage: Pipeline stage name

        Returns:
            List of article data
        """
        buffer_file = self.memory_path / "buffer" / f"{stage}.jsonl"

        if not buffer_file.exists():
            return []

        data = []
        with open(buffer_file, "r", encoding="utf-8") as f:
            for line in f:
                data.append(json.loads(line.strip()))

        return data
