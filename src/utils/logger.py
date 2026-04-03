"""Structured logging for Insight Curator pipeline."""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class PipelineFormatter(logging.Formatter):
    """Custom formatter with emoji stage indicators."""

    STAGE_ICONS = {
        "collection": "📥",
        "triage": "🔍",
        "evaluation": "⭐",
        "evolution": "🧬",
        "deep_read": "📖",
        "synthesis": "📝",
        "obsidian": "💾",
        "pipeline": "🚀",
    }

    def format(self, record: logging.LogRecord) -> str:
        stage = getattr(record, "stage", None)
        if stage and stage in self.STAGE_ICONS:
            record.stage_icon = self.STAGE_ICONS[stage]
        else:
            record.stage_icon = "  "
        return super().format(record)


class StageAdapter(logging.LoggerAdapter):
    """Logger adapter that adds stage context."""

    def process(self, msg, kwargs):
        kwargs.setdefault("extra", {}).update(self.extra)
        return msg, kwargs


def setup_logger(
    name: str = "insight_curator",
    level: Optional[str] = None,
    log_dir: Optional[Path] = None,
) -> logging.Logger:
    """
    Set up the application logger.

    Args:
        name: Logger name
        level: Log level (defaults to INSIGHT_LOG_LEVEL env var or INFO)
        log_dir: Directory for log files (optional)

    Returns:
        Configured logger
    """
    if level is None:
        level = os.environ.get("INSIGHT_LOG_LEVEL", "INFO")

    logger = logging.getLogger(name)

    # Avoid duplicate handlers on repeated calls
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_fmt = PipelineFormatter(
        fmt="%(stage_icon)s %(message)s",
        datefmt="%H:%M:%S",
    )
    console_handler.setFormatter(console_fmt)
    console_handler.setLevel(logging.INFO)
    logger.addHandler(console_handler)

    # File handler (if log_dir provided)
    if log_dir:
        log_dir = Path(log_dir)
        log_dir.mkdir(parents=True, exist_ok=True)

        date_str = datetime.now().strftime("%Y-%m-%d")
        file_handler = logging.FileHandler(
            log_dir / f"pipeline_{date_str}.log",
            encoding="utf-8",
        )
        file_fmt = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] [%(stage)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler.setFormatter(file_fmt)
        file_handler.setLevel(logging.DEBUG)

        # Add default stage for file handler
        file_handler.addFilter(
            lambda record: setattr(
                record, "stage", getattr(record, "stage", "general")
            )
            or True
        )
        logger.addHandler(file_handler)

    return logger


def get_stage_logger(
    stage: str, base_logger: Optional[logging.Logger] = None
) -> StageAdapter:
    """
    Get a logger adapter for a specific pipeline stage.

    Args:
        stage: Pipeline stage name
        base_logger: Base logger (defaults to main logger)

    Returns:
        Stage-specific logger adapter
    """
    if base_logger is None:
        base_logger = logging.getLogger("insight_curator")

    return StageAdapter(base_logger, {"stage": stage})
