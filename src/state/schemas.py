"""Data models for Insight Curator state management."""

from typing import Optional

from pydantic import BaseModel


class RssCursor(BaseModel):
    """RSS feed cursor for incremental fetching."""

    cursor: str
    updated_at: str


class ArticleScore(BaseModel):
    """Structured output schema for article scoring."""

    resonance_score: int  # 0-100
    novelty_score: int  # 0-100
    justification: str


class PreferenceSignal(BaseModel):
    """Preference signal extracted from user feedback."""

    emerging_topics: list[str]
    deprecated_topics: list[str]
    reasoning: str
    timestamp: str


class PipelineRun(BaseModel):
    """Record of a single pipeline execution."""

    run_id: str
    started_at: str
    completed_at: Optional[str] = None
    status: str  # "running", "completed", "failed"
    stages_completed: list[str] = []
    articles_collected: int = 0
    articles_triaged: int = 0
    articles_scored: int = 0
    error_message: Optional[str] = None
    metrics: Optional[dict] = None
