"""State management for Insight Curator pipeline."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from ..utils.io import atomic_write_file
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
        (self.memory_path / "logs" / "pipeline_runs").mkdir(
            parents=True, exist_ok=True
        )
        (self.memory_path / "logs" / "history_prompts").mkdir(
            parents=True, exist_ok=True
        )
        (self.memory_path / "buffer").mkdir(parents=True, exist_ok=True)

    def _atomic_write(self, path: Path, data: Any) -> None:
        """
        Write data to file atomically using temp file + rename.

        Args:
            path: Target file path
            data: Data to write (will be converted to JSON if not string)
        """
        atomic_write_file(path, data)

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

    def save_scoring_criteria(
        self, content: str, version: Optional[str] = None
    ) -> None:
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

        history_file = (
            self.memory_path / "logs" / "history_prompts"
            / f"criteria_{version}.md"
        )
        self._atomic_write(history_file, content)

    def _default_scoring_criteria(self) -> str:
        """Return default scoring criteria for Phase 1."""
        return """# Scoring Criteria for Article Evaluation

You are a strict evaluator scoring articles for a software engineer. \
Use the FULL 0-100 range. Most articles should score between 40-80. \
Reserve 85+ for truly exceptional content. A batch of 10 articles \
should have a standard deviation of at least 10 points.

## High-Interest Topics (Core)
- Agent systems, orchestration, and multi-agent architectures
- LLM inference optimization and deployment
- Developer tooling innovations (IDE, CLI, CI/CD)

## Medium-Interest Topics (Adjacent)
- General ML/DL architectures and training techniques
- Distributed systems and cloud infrastructure
- Open-source ecosystem updates

## Low-Interest Topics (Peripheral)
- Consumer product announcements without technical depth
- Business/funding news unless it signals a technical shift
- Broad industry commentary without concrete insights

## Scoring Guidelines — Resonance Score

How well does this article align with the user's interests?

- 90-100: Directly solves a current problem or introduces a paradigm \
shift in a core topic. Extremely rare — at most 1 per batch.
- 75-89: Highly relevant to core topics with actionable insights \
or novel architecture details.
- 60-74: Related to medium-interest topics, or covers core topics \
at a surface level without actionable depth.
- 40-59: Tangentially related. Adjacent domain, limited crossover.
- 0-39: Not relevant. Consumer news, marketing content, or unrelated domains.

## Scoring Guidelines — Novelty Score

How much genuinely new information does this provide?

- 90-100: First report of a breakthrough, new framework release, or \
paradigm-defining paper. Must be something not seen before. Extremely rare.
- 75-89: Introduces a meaningfully new approach, architecture, \
or technique with evidence. Original research or first-hand case study.
- 60-74: New angle on a known concept, useful benchmark results, \
or practical implementation details of existing ideas.
- 40-59: Incremental update, summary of recent developments, \
or repackaging of known information with limited new insight.
- 20-39: Rehash of well-known ideas. Tutorial-level content.
- 0-19: Pure duplicate or trivially obvious content.

## Calibration Examples

- An article announcing a new Agent OS with detailed architecture \
→ Resonance 85, Novelty 80
- A blog post summarizing "what are AI agents" \
→ Resonance 45, Novelty 25
- A case study on scaling 100 agents in parallel with metrics \
→ Resonance 88, Novelty 75
- A funding announcement for an AI startup \
→ Resonance 35, Novelty 30
- A new paper on memory architectures with benchmark comparisons \
→ Resonance 80, Novelty 82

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
