"""Unified configuration manager for Insight Curator."""

import json
import os
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field


class FreshRSSConfig(BaseModel):
    """FreshRSS connection configuration."""
    url: str = Field(description="FreshRSS API URL")
    user: str = Field(default="", description="FreshRSS username")
    token: str = Field(default="", description="FreshRSS API token")


class ObsidianConfig(BaseModel):
    """Obsidian vault configuration."""
    root: str = Field(description="Path to Obsidian vault")
    inbox_dir: str = Field(default="Agent_Inbox", description="Inbox subdirectory")


class PipelineConfig(BaseModel):
    """Pipeline execution configuration."""
    batch_size: int = Field(default=50, description="Number of articles to fetch")
    top_k: int = Field(default=10, description="Number of top articles")
    min_score: int = Field(default=60, description="Minimum score threshold")
    max_concurrent: int = Field(default=3, description="Max concurrent API calls")
    enable_evolution: bool = Field(default=False, description="Enable self-evolution")
    enable_browser: bool = Field(default=False, description="Enable browser fetching")


class ModelConfig(BaseModel):
    """LLM model configuration."""
    llm_provider: str = Field(
        default="claude", description="LLM provider: claude or openai"
    )
    claude_model: str = Field(default="claude-sonnet-4-20250514")
    claude_api_key: Optional[str] = Field(default=None)
    local_model: Optional[str] = Field(
        default=None, description="Local LLM model name"
    )
    openai_api_key: Optional[str] = Field(default=None)
    openai_base_url: Optional[str] = Field(
        default=None, description="OpenAI-compatible API base URL"
    )
    openai_model: Optional[str] = Field(default=None)


class AppConfig(BaseModel):
    """Top-level application configuration."""
    freshrss: FreshRSSConfig
    obsidian: ObsidianConfig
    pipeline: PipelineConfig = Field(default_factory=PipelineConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    log_level: str = Field(default="INFO")
    project_root: Path = Field(default_factory=Path.cwd)


class ConfigManager:
    """Loads and validates configuration from multiple sources."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = Path(project_root) if project_root else Path.cwd()
        self._config: Optional[AppConfig] = None

    @property
    def config(self) -> AppConfig:
        if self._config is None:
            self._config = self._load()
        return self._config

    def _load(self) -> AppConfig:
        """Load config from environment variables, with optional YAML/JSON overrides."""
        # 1. Required env vars
        freshrss_url = self._require_env("INSIGHT_FRESHRSS_URL")
        # FreshRSS credentials only needed for GReader API mode (no query params)
        if "?" not in freshrss_url:
            freshrss_user = self._require_env("INSIGHT_FRESHRSS_USER")
            freshrss_token = self._require_env("INSIGHT_FRESHRSS_TOKEN")
        else:
            freshrss_user = os.environ.get("INSIGHT_FRESHRSS_USER", "")
            freshrss_token = os.environ.get("INSIGHT_FRESHRSS_TOKEN", "")
        freshrss = FreshRSSConfig(
            url=freshrss_url,
            user=freshrss_user,
            token=freshrss_token,
        )

        obsidian = ObsidianConfig(
            root=self._require_env("INSIGHT_OBSIDIAN_ROOT"),
        )

        # 2. Pipeline config: env vars with defaults
        pipeline = PipelineConfig(
            batch_size=int(os.environ.get("INSIGHT_BATCH_SIZE", "50")),
            top_k=int(os.environ.get("INSIGHT_TOP_K", "10")),
            min_score=int(os.environ.get("INSIGHT_MIN_SCORE", "60")),
            max_concurrent=int(os.environ.get("INSIGHT_MAX_CONCURRENT", "3")),
            enable_evolution=os.environ.get(
                "INSIGHT_ENABLE_EVOLUTION", ""
            ).lower() in ("1", "true", "yes"),
            enable_browser=os.environ.get(
                "INSIGHT_ENABLE_BROWSER", ""
            ).lower() in ("1", "true", "yes"),
        )

        # 3. Model config
        model = ModelConfig(
            llm_provider=os.environ.get("INSIGHT_LLM_PROVIDER", "claude"),
            claude_model=os.environ.get(
                "INSIGHT_CLAUDE_MODEL",
                ModelConfig.model_fields["claude_model"].default,
            ),
            claude_api_key=os.environ.get("ANTHROPIC_API_KEY"),
            local_model=os.environ.get("INSIGHT_LOCAL_MODEL"),
            openai_api_key=os.environ.get("INSIGHT_OPENAI_API_KEY"),
            openai_base_url=os.environ.get("INSIGHT_OPENAI_BASE_URL"),
            openai_model=os.environ.get("INSIGHT_OPENAI_MODEL"),
        )

        # 4. Optional YAML override (env vars take precedence)
        yaml_path = (
            self.project_root / "skills" / "orchestrator"
            / "config" / "pipeline.yaml"
        )
        if yaml_path.exists():
            yaml_overrides = self._load_yaml(yaml_path)
            if "pipeline" in yaml_overrides:
                for k, v in yaml_overrides["pipeline"].items():
                    env_key = f"INSIGHT_{k.upper()}"
                    if hasattr(pipeline, k) and os.environ.get(env_key) is None:
                        setattr(pipeline, k, v)

        return AppConfig(
            freshrss=freshrss,
            obsidian=obsidian,
            pipeline=pipeline,
            model=model,
            log_level=os.environ.get("INSIGHT_LOG_LEVEL", "INFO"),
            project_root=self.project_root,
        )

    def _require_env(self, key: str) -> str:
        value = os.environ.get(key)
        if not value:
            raise ValueError(f"Required environment variable {key} is not set")
        return value

    def _load_yaml(self, path: Path) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def load_keywords(self) -> dict:
        """Load keyword configuration."""
        kw_path = self.project_root / "config" / "keywords.json"
        if not kw_path.exists():
            return {"keywords": {}, "sources": {}, "thresholds": {}}
        with open(kw_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def validate(self) -> list[str]:
        """Validate configuration and return list of warnings.

        Raises:
            ValueError: For critical missing configuration (API keys)
        """
        warnings = []
        cfg = self.config

        obsidian_path = Path(cfg.obsidian.root).expanduser()
        if not obsidian_path.exists():
            warnings.append(f"Obsidian vault path does not exist: {obsidian_path}")

        if cfg.model.llm_provider == "claude" and not cfg.model.claude_api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY is required when llm_provider=claude"
            )

        if (
            cfg.model.llm_provider == "openai"
            and not cfg.model.openai_api_key
        ):
            raise ValueError(
                "INSIGHT_OPENAI_API_KEY is required when llm_provider=openai"
            )

        if cfg.pipeline.enable_evolution:
            warnings.append(
                "Self-evolution is enabled — "
                "scoring criteria may change between runs"
            )

        if cfg.pipeline.enable_browser:
            warnings.append(
                "Browser fetching is enabled — "
                "requires playwright to be installed"
            )

        return warnings
