"""Pipeline Orchestrator for Insight Curator.

Coordinates the 6-stage pipeline:
Collection → Triage → Evaluation → Deep Read → Synthesis.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from skills.collector.scripts.fetch_rss import Collector
from skills.evaluator.scripts.semantic_score import Evaluator
from skills.miner.scripts.mine_preferences import PreferenceMiner
from skills.pyramid.scripts.generate_brief import PyramidGenerator
from skills.scanner.scripts.scan_feedback import ObsidianScanner
from skills.synthesizer.scripts.synthesize_prompt import PromptSynthesizer
from skills.triage.scripts.local_triage import TriageEngine

from .models import create_llm_client
from .state.manager import StateManager
from .state.schemas import PipelineRun
from .utils.logger import get_stage_logger, setup_logger
from .utils.metrics import PipelineMetrics
from .utils.obsidian_io import ObsidianIO


class PipelineOrchestrator:
    """
    Main orchestrator that executes the 6-stage pipeline.

    Logic aligns with TOOLS.md instructions.
    """

    def __init__(self, project_path: Optional[Path] = None):
        """
        Initialize orchestrator.

        Args:
            project_path: Project root path (defaults to current directory)
        """
        if project_path is None:
            project_path = Path.cwd()

        self.project_path = Path(project_path)

        # Load keyword config for triage and source scoring
        self._keywords_config = self._load_keywords_config()

        # Initialize components
        self.logger = setup_logger(log_dir=self.project_path / "logs")
        self.state = StateManager(self.project_path / "memory")
        self.llm_client = create_llm_client()
        self.collector = Collector(self.state)
        self.evaluator = Evaluator(
            self.state,
            claude_client=self.llm_client,
            source_config=self._keywords_config.get("sources", {}),
        )
        self.pyramid = PyramidGenerator(claude_client=self.llm_client)
        self.obsidian = ObsidianIO()

    def _load_keywords_config(self) -> dict:
        """Load keywords config for triage and source scoring."""
        kw_path = self.project_path / "config" / "keywords.json"
        if kw_path.exists():
            with open(kw_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"keywords": {}, "sources": {}, "thresholds": {}}

    async def run(
        self,
        batch_size: int = 50,
        top_k: int = 10,
        min_score: int = 60,
        enable_evolution: bool = False,
        dry_run: bool = False,
    ) -> PipelineRun:
        """
        Execute complete pipeline.

        Args:
            batch_size: Number of articles to fetch
            top_k: Number of top articles to select
            enable_evolution: Whether to run the self-evolution stage

        Returns:
            Pipeline run record
        """
        # Start pipeline run
        run = self.state.start_pipeline_run()
        metrics = PipelineMetrics()
        metrics.start()

        try:
            self.logger.info(
                "Starting Insight Curator pipeline - Run ID: %s",
                run.run_id,
                extra={"stage": "pipeline"},
            )

            # Stage 0: Evolution (self-improving scoring criteria)
            with metrics.stage("evolution") as m:
                if enable_evolution:
                    log = get_stage_logger("evolution", self.logger)
                    log.info("Running self-evolution...")
                    try:
                        obsidian_root = Path(
                            os.environ.get("INSIGHT_OBSIDIAN_ROOT", "")
                        ).expanduser()
                        scanner = ObsidianScanner(obsidian_root)
                        signals = scanner.scan_daily_briefs(days=7)
                        m.items_in = len(signals)
                        log.info("Found %d feedback signals", len(signals))

                        if signals:
                            miner = PreferenceMiner()
                            # Build source mapping from previous evaluation buffer
                            scored_buffer = self.state.read_buffer("l2_scored")
                            scored_sources = {
                                item.get("title", "").lower().strip(): item.get(
                                    "source", ""
                                )
                                for item in scored_buffer
                                if item.get("title") and item.get("source")
                            }
                            raw_preferences = miner.mine(
                                signals,
                                scored_sources=scored_sources or None,
                            )
                            preferences = miner.to_dict(raw_preferences)
                            log.info("Mined preferences from %d signals", len(signals))

                            has_meaningful_data = any(
                                preferences.get(k)
                                for k in (
                                    "high_resonance_keywords",
                                    "emerging_topics",
                                    "preferred_sources",
                                )
                            )

                            if has_meaningful_data:
                                synthesizer = PromptSynthesizer(
                                    claude_client=self.llm_client
                                )
                                current_criteria = self.state.load_scoring_criteria()
                                new_criteria = await synthesizer.synthesize(
                                    preferences, current_criteria
                                )
                                self.state.save_scoring_criteria(new_criteria)
                                m.api_calls = 1
                                m.items_out = 1
                                log.info("Scoring criteria updated")
                            else:
                                log.info("No significant preference changes detected")
                        else:
                            log.info("No feedback signals found, skipping evolution")

                        run.stages_completed.append("evolution")
                    except Exception as e:
                        log.warning("Evolution stage failed (non-fatal): %s", e)
                        m.errors = 1
                        run.stages_completed.append("evolution_failed")
                else:
                    run.stages_completed.append("evolution_skipped")

            # Stage 2: Collection
            with metrics.stage("collection") as m:
                log = get_stage_logger("collection", self.logger)
                log.info("Stage 1: Collecting articles from RSS...")
                articles = self.collector.fetch_incremental(batch_size)
                m.items_in = batch_size
                m.items_out = len(articles)

                if not articles:
                    log.info("No new articles found. Pipeline completed.")
                    run.status = "completed"
                    run.completed_at = datetime.now().isoformat()
                    metrics.finish()
                    run.metrics = metrics.to_dict()
                    self.state.update_pipeline_run(run)
                    self.logger.info(
                        "\n%s", metrics.summary(), extra={"stage": "pipeline"}
                    )
                    return run

                run.articles_collected = len(articles)
                log.info("Collected %d articles", len(articles))
                run.stages_completed.append("collection")

            # Stage 3: Triage (keyword filtering)
            with metrics.stage("triage") as m:
                log = get_stage_logger("triage", self.logger)
                log.info("Stage 2: Triage (keyword filtering)...")
                m.items_in = len(articles)

                tech_keywords = (
                    self._keywords_config
                    .get("keywords", {})
                    .get("tech", [])
                )
                if tech_keywords:
                    triage = TriageEngine()
                    triaged_articles = triage.filter_by_keywords(
                        articles, tech_keywords, mode="include"
                    )
                    # Fall back to all articles if triage filters everything
                    if not triaged_articles:
                        log.warning(
                            "Triage filtered all articles, "
                            "falling back to unfiltered list"
                        )
                        triaged_articles = articles
                else:
                    triaged_articles = articles

                m.items_out = len(triaged_articles)
                run.articles_triaged = len(triaged_articles)
                log.info(
                    "%d/%d articles passed triage",
                    len(triaged_articles),
                    len(articles),
                )
                run.stages_completed.append("triage")

            # Stage 4: Evaluation
            with metrics.stage("evaluation") as m:
                log = get_stage_logger("evaluation", self.logger)
                log.info("Stage 3: Evaluating articles with Claude...")
                m.items_in = len(triaged_articles)
                scored_articles = await self.evaluator.score_batch(triaged_articles)
                m.api_calls = len(scored_articles)
                run.articles_scored = len(scored_articles)
                log.info("Scored %d articles", len(scored_articles))

                # Select top K
                top_articles = self.evaluator.select_top_k(
                    scored_articles, k=top_k, min_score=min_score
                )
                m.items_out = len(top_articles)
                log.info(
                    "Selected top %d articles (score >= %d)",
                    len(top_articles),
                    min_score,
                )
                run.stages_completed.append("evaluation")

                # Persist scored articles for future evolution runs
                self.state.write_buffer(
                    "l2_scored",
                    [
                        {
                            "title": sa.article.title,
                            "source": sa.article.source,
                            "domain": sa.article.domain,
                            "score": sa.total_score,
                        }
                        for sa in scored_articles
                    ],
                )

            # Stage 5: Deep Read (browser-based full content extraction)
            with metrics.stage("deep_read") as m:
                log = get_stage_logger("deep_read", self.logger)
                log.info("Stage 4: Fetching full content...")
                m.items_in = len(top_articles)
                has_full_content = False

                try:
                    from skills.browser.scripts.fetch_content import BrowserExecutor

                    urls = [sa.article.url for sa in top_articles]
                    async with BrowserExecutor(headless=True, timeout=30) as browser:
                        results = await browser.fetch_batch(urls)

                    fetched = 0
                    for sa in top_articles:
                        content = results.get(sa.article.url)
                        if content:
                            sa.article.full_content = content
                            fetched += 1

                    m.items_out = fetched
                    has_full_content = fetched > 0
                    log.info(
                        "Fetched full content for %d/%d articles",
                        fetched,
                        len(top_articles),
                    )
                except ImportError:
                    log.info("Playwright not installed, using RSS summaries")
                    m.items_out = 0
                except Exception as e:
                    log.warning("Browser fetch failed (using RSS summaries): %s", e)
                    m.errors = 1
                    m.items_out = 0

                run.stages_completed.append("deep_read")

            # Stage 6: Synthesis
            with metrics.stage("synthesis") as m:
                log = get_stage_logger("synthesis", self.logger)
                log.info("Stage 5: Generating pyramid brief...")
                m.items_in = len(top_articles)
                brief = await self.pyramid.generate(
                    top_articles, include_full_content=has_full_content
                )
                m.api_calls = 1
                m.items_out = 1
                log.info("Generated pyramid brief")
                run.stages_completed.append("synthesis")

            # Write to Obsidian
            with metrics.stage("obsidian_write") as m:
                log = get_stage_logger("obsidian", self.logger)
                m.items_in = 1
                if dry_run:
                    log.info("DRY RUN - Brief output:\n%s", brief)
                    output_path = None
                    m.items_out = 0
                else:
                    log.info("Writing to Obsidian...")
                    output_path = self.obsidian.create_daily_brief(brief)
                    m.items_out = 1
                    log.info("Saved to: %s", output_path)

            # Complete run
            metrics.finish()
            run.status = "completed"
            run.completed_at = datetime.now().isoformat()
            run.metrics = metrics.to_dict()
            self.state.update_pipeline_run(run)

            self.logger.info(
                "\n%s", metrics.summary(), extra={"stage": "pipeline"}
            )
            self.logger.info(
                "Articles processed: %d",
                run.articles_collected,
                extra={"stage": "pipeline"},
            )
            self.logger.info(
                "Top articles: %d", len(top_articles), extra={"stage": "pipeline"}
            )
            self.logger.info(
                "Output: %s", output_path, extra={"stage": "pipeline"}
            )

            return run

        except Exception as e:
            self.logger.error(
                "Pipeline failed: %s", e, extra={"stage": "pipeline"}
            )
            metrics.finish()
            run.status = "failed"
            run.error_message = str(e)
            run.completed_at = datetime.now().isoformat()
            run.metrics = metrics.to_dict()
            self.state.update_pipeline_run(run)
            raise
