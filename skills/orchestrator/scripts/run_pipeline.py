#!/usr/bin/env python3
"""Run Insight Curator pipeline.

Main entry point for the orchestrator skill.
Coordinates all pipeline stages using the modular skill structure.
"""

import argparse
import asyncio
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from skills.collector.scripts.fetch_rss import Collector
from skills.evaluator.scripts.semantic_score import Evaluator
from skills.pyramid.scripts.generate_brief import PyramidGenerator
from skills.triage.scripts.local_triage import TriageEngine
from src.state.manager import StateManager
from src.utils.obsidian_io import ObsidianIO

# Project root for config/env file resolution
script_dir = Path(__file__).parent
project_root = script_dir.parent.parent.parent


class PipelineOrchestrator:
    """Orchestrates the complete Insight Curator pipeline."""

    def __init__(self, project_root: Path):
        """
        Initialize orchestrator.

        Args:
            project_root: Project root directory
        """
        self.project_root = project_root

        # Load pipeline config
        config_path = project_root / "skills" / "orchestrator" / "config" / "pipeline.yaml"
        with open(config_path) as f:
            self.config = yaml.safe_load(f)

        # Initialize state manager
        self.state = StateManager()

    async def run(
        self,
        batch_size: int = None,
        top_k: int = None,
        min_score: int = None
    ):
        """
        Run complete pipeline.

        Args:
            batch_size: Override config batch size
            top_k: Override config top_k
            min_score: Override config min_score

        Returns:
            Pipeline run result
        """
        # Use config defaults if not overridden
        batch_size = batch_size or self.config["pipeline"]["batch_size"]
        top_k = top_k or self.config["pipeline"]["top_k"]
        min_score = min_score or self.config["pipeline"]["min_score"]

        print("🚀 Starting Insight Curator Pipeline")
        print(f"   Batch size: {batch_size}")
        print(f"   Top K: {top_k}")
        print(f"   Min score: {min_score}")

        # Stage 1: Collection
        print("\n📥 Stage 1: Collection")
        collector = Collector(self.state)
        articles = collector.fetch_incremental(batch_size=batch_size)
        print(f"   Collected {len(articles)} articles")

        if not articles:
            print("   ⚠️  No articles collected, stopping pipeline")
            return None

        # Stage 2: Triage (optional in Phase 1)
        if self.config["pipeline"]["triage"]["enabled"]:
            print("\n🔍 Stage 2: Triage")
            triage = TriageEngine()
            keywords = self.config["pipeline"]["triage"]["keywords"]
            articles = triage.filter_by_keywords(articles, keywords, mode="include")
            print(f"   Filtered to {len(articles)} articles")
        else:
            print("\n🔍 Stage 2: Triage (skipped)")

        # Stage 3: Evaluation
        print("\n📊 Stage 3: Evaluation")
        evaluator = Evaluator(self.state)
        scored_articles = await evaluator.score_batch(articles)
        print(f"   Scored {len(scored_articles)} articles")

        # Select top articles
        top_articles = evaluator.select_top_k(scored_articles, k=top_k, min_score=min_score)
        print(f"   Selected top {len(top_articles)} articles")

        if not top_articles:
            print("   ⚠️  No articles met quality threshold")
            return None

        # Stage 4: Deep Read (Phase 2)
        if self.config["pipeline"]["browser"]["enabled"]:
            print("\n📖 Stage 4: Deep Read")
            print("   (Coming in Phase 2)")
        else:
            print("\n📖 Stage 4: Deep Read (skipped)")

        # Stage 5: Synthesis
        print("\n✨ Stage 5: Synthesis")
        generator = PyramidGenerator()
        brief = await generator.generate(top_articles, include_full_content=False)

        # Write to Obsidian
        obsidian_root = os.environ.get("INSIGHT_OBSIDIAN_ROOT")
        if obsidian_root:
            obsidian = ObsidianIO(Path(obsidian_root))
            output_path = obsidian.create_daily_brief(brief)
            print(f"   📝 Written to: {output_path}")
        else:
            print("   ⚠️  OBSIDIAN_ROOT not set, skipping write")

        # Stage 6: Feedback Loop (Phase 2)
        if self.config["pipeline"]["feedback"]["enabled"]:
            print("\n🔄 Stage 6: Feedback Loop")
            print("   (Coming in Phase 2)")
        else:
            print("\n🔄 Stage 6: Feedback Loop (skipped)")

        print("\n✅ Pipeline completed successfully!")

        return {
            "status": "completed",
            "articles_collected": len(articles),
            "articles_scored": len(scored_articles),
            "articles_selected": len(top_articles)
        }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Insight Curator Pipeline - Intelligent RSS curation"
    )

    parser.add_argument(
        "--stage",
        choices=["collect", "triage", "evaluate", "synthesize", "all"],
        default="all",
        help="Pipeline stage to run (default: all)",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        help="Number of articles to fetch (overrides config)",
    )

    parser.add_argument(
        "--top-k",
        type=int,
        help="Number of top articles to select (overrides config)",
    )

    parser.add_argument(
        "--min-score",
        type=int,
        help="Minimum score threshold (overrides config)",
    )

    parser.add_argument(
        "--env-file",
        type=str,
        default=".env",
        help="Path to environment file (default: .env)",
    )

    args = parser.parse_args()

    # Load environment variables
    env_file = project_root / args.env_file
    if env_file.exists():
        load_dotenv(env_file)
        print(f"✅ Loaded environment from {env_file}")
    else:
        print(f"⚠️  Warning: Environment file {env_file} not found")

    # Verify required environment variables
    required_vars = [
        "INSIGHT_FRESHRSS_URL",
        "INSIGHT_FRESHRSS_USER",
        "INSIGHT_FRESHRSS_TOKEN",
        "INSIGHT_OBSIDIAN_ROOT",
        "ANTHROPIC_API_KEY",
    ]

    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    if missing_vars:
        print("❌ Error: Missing required environment variables:")
        for var in missing_vars:
            print(f"   - {var}")
        print("\nPlease set them in your .env file or environment")
        return 1

    # Run pipeline
    try:
        orchestrator = PipelineOrchestrator(project_root)

        if args.stage == "all":
            result = asyncio.run(
                orchestrator.run(
                    batch_size=args.batch_size,
                    top_k=args.top_k,
                    min_score=args.min_score,
                )
            )

            if result and result.get("status") == "completed":
                return 0
            else:
                return 1

        else:
            print("⚠️  Running specific stages not yet implemented")
            print("   Use --stage all to run the complete pipeline")
            return 1

    except Exception as e:
        print(f"\n❌ Pipeline failed with error: {e}")
        import traceback

        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
