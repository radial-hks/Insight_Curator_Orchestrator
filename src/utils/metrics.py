"""Pipeline execution metrics and timing."""

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class StageMetric:
    """Metrics for a single pipeline stage."""
    name: str
    duration_s: float = 0.0
    items_in: int = 0
    items_out: int = 0
    api_calls: int = 0
    errors: int = 0


@dataclass
class PipelineMetrics:
    """Aggregated metrics for a full pipeline run."""
    stages: list[StageMetric] = field(default_factory=list)
    total_duration_s: float = 0.0
    _start_time: Optional[float] = field(default=None, repr=False)

    def start(self):
        self._start_time = time.monotonic()

    def finish(self):
        if self._start_time:
            self.total_duration_s = round(time.monotonic() - self._start_time, 2)

    @contextmanager
    def stage(self, name: str):
        """Context manager to time a pipeline stage."""
        metric = StageMetric(name=name)
        start = time.monotonic()
        try:
            yield metric
        finally:
            metric.duration_s = round(time.monotonic() - start, 2)
            self.stages.append(metric)

    def summary(self) -> str:
        """Generate a human-readable summary."""
        lines = [
            f"Pipeline completed in {self.total_duration_s}s",
            "",
            f"{'Stage':<20} {'Duration':>8} {'In':>6} {'Out':>6} {'API':>6} {'Err':>5}",
            "-" * 55,
        ]
        for s in self.stages:
            lines.append(
                f"{s.name:<20} {s.duration_s:>7.1f}s"
                f" {s.items_in:>6} {s.items_out:>6}"
                f" {s.api_calls:>6} {s.errors:>5}"
            )
        lines.append("-" * 55)
        lines.append(
            f"{'TOTAL':<20} {self.total_duration_s:>7.1f}s"
        )
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Serialize to dict for JSON storage."""
        return {
            "total_duration_s": self.total_duration_s,
            "stages": [
                {
                    "name": s.name,
                    "duration_s": s.duration_s,
                    "items_in": s.items_in,
                    "items_out": s.items_out,
                    "api_calls": s.api_calls,
                    "errors": s.errors,
                }
                for s in self.stages
            ],
        }
