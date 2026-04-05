#!/usr/bin/env python3
"""CLI entry point for Insight Curator pipeline."""

import argparse
import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from src.state.manager import StateManager
from src.utils.scheduler import IdempotencyGuard, PipelineLock


def _resolve_project_path(args) -> Path:
    """Resolve project path from CLI args."""
    return Path(args.project_path) if args.project_path else Path(__file__).parent


def cmd_show_criteria(args):
    """Print current scoring criteria and exit."""
    project_path = _resolve_project_path(args)
    state = StateManager(project_path / "memory")
    criteria = state.load_scoring_criteria()
    print(criteria)
    return 0


def cmd_rollback_criteria(args):
    """Rollback scoring criteria to a specific version."""
    project_path = _resolve_project_path(args)
    state = StateManager(project_path / "memory")
    version = args.rollback_criteria
    history_file = (
        project_path / "memory" / "logs"
        / "history_prompts" / f"criteria_{version}.md"
    )
    if not history_file.exists():
        print(f"❌ Version '{version}' not found.")
        history_dir = project_path / "memory" / "logs" / "history_prompts"
        if history_dir.exists():
            versions = sorted(history_dir.glob("criteria_*.md"))
            if versions:
                print("Available versions:")
                for v in versions:
                    print(f"  - {v.stem.replace('criteria_', '')}")
        return 1
    content = history_file.read_text(encoding="utf-8")
    state.save_scoring_criteria(content)
    print(f"✅ Scoring criteria rolled back to version '{version}'")
    return 0


def cmd_status(args):
    """Show last pipeline run status."""
    project_path = _resolve_project_path(args)
    runs_dir = project_path / "memory" / "logs" / "pipeline_runs"
    if not runs_dir.exists():
        print("No pipeline runs found.")
        return 0
    run_files = sorted(runs_dir.glob("*.json"), reverse=True)
    if not run_files:
        print("No pipeline runs found.")
        return 0
    latest = json.loads(run_files[0].read_text())
    print(f"Last run: {latest.get('run_id', 'unknown')}")
    print(f"  Status: {latest.get('status', 'unknown')}")
    print(f"  Started: {latest.get('started_at', 'unknown')}")
    print(f"  Completed: {latest.get('completed_at', 'unknown')}")
    print(f"  Articles collected: {latest.get('articles_collected', 0)}")
    print(f"  Articles scored: {latest.get('articles_scored', 0)}")
    print(f"  Stages: {', '.join(latest.get('stages_completed', []))}")
    if latest.get('error_message'):
        print(f"  Error: {latest['error_message']}")
    return 0


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Insight Curator - Intelligent information curation pipeline"
    )

    parser.add_argument(
        "--run",
        action="store_true",
        help="Run the complete pipeline",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="Number of articles to fetch (default: 50)",
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=10,
        help="Number of top articles to select (default: 10)",
    )

    parser.add_argument(
        "--min-score",
        type=int,
        default=60,
        help="Minimum score threshold (default: 60)",
    )

    parser.add_argument(
        "--enable-evolution",
        action="store_true",
        help="Enable self-evolution stage (updates scoring criteria from feedback)",
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Force run even if today's brief already exists",
    )

    parser.add_argument(
        "--no-lock",
        action="store_true",
        help="Skip file lock (not recommended for cron)",
    )

    parser.add_argument(
        "--env-file",
        type=str,
        default=".env",
        help="Path to environment file (default: .env)",
    )

    parser.add_argument(
        "--project-path",
        type=str,
        default=None,
        help="Project root path (default: current directory)",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run pipeline without writing to Obsidian",
    )

    parser.add_argument(
        "--show-criteria",
        action="store_true",
        help="Show current scoring criteria and exit",
    )

    parser.add_argument(
        "--rollback-criteria",
        type=str,
        metavar="VERSION",
        help="Rollback scoring criteria to VERSION",
    )

    parser.add_argument(
        "--status",
        action="store_true",
        help="Show last pipeline run status",
    )

    args = parser.parse_args()

    # Handle info commands first (don't need env vars)
    if args.show_criteria:
        return cmd_show_criteria(args)
    if args.rollback_criteria:
        return cmd_rollback_criteria(args)
    if args.status:
        return cmd_status(args)

    # Load environment variables
    env_file = Path(args.env_file)
    if env_file.exists():
        load_dotenv(env_file)
        print(f"Loaded environment from {env_file}")
    else:
        print(f"Warning: Environment file {env_file} not found")

    # Verify required environment variables
    required_vars = [
        "INSIGHT_FRESHRSS_URL",
        "INSIGHT_OBSIDIAN_ROOT",
    ]
    # FreshRSS credentials only needed for GReader API mode (no query params in URL)
    freshrss_url = os.environ.get("INSIGHT_FRESHRSS_URL", "")
    if "?" not in freshrss_url:
        required_vars.extend(["INSIGHT_FRESHRSS_USER", "INSIGHT_FRESHRSS_TOKEN"])
    provider = os.environ.get("INSIGHT_LLM_PROVIDER", "claude")
    if provider == "openai":
        required_vars.append("INSIGHT_OPENAI_API_KEY")
    else:
        required_vars.append("ANTHROPIC_API_KEY")

    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    if missing_vars:
        print(
            "Error: Missing required environment variables: "
            f"{', '.join(missing_vars)}"
        )
        print("Please set them in your .env file or environment")
        return 1

    # Determine project path
    project_path = _resolve_project_path(args)

    # Run pipeline
    if args.run:
        # Idempotency check
        if not args.force:
            obsidian_root = os.environ.get("INSIGHT_OBSIDIAN_ROOT", "")
            if obsidian_root:
                inbox = Path(obsidian_root).expanduser()
                guard = IdempotencyGuard(inbox / "Agent_Inbox")
                if guard.has_run_today():
                    print("ℹ️  Today's brief already exists. Use --force to re-run.")
                    return 0

        def _run_pipeline():
            from src.orchestrator import PipelineOrchestrator

            orchestrator = PipelineOrchestrator(project_path)
            run = asyncio.run(
                orchestrator.run(
                    batch_size=args.batch_size,
                    top_k=args.top_k,
                    min_score=args.min_score,
                    enable_evolution=args.enable_evolution,
                    dry_run=args.dry_run,
                )
            )
            print(f"\n🎉 Pipeline run completed: {run.run_id}")
            print(f"   Status: {run.status}")
            print(f"   Stages completed: {', '.join(run.stages_completed)}")
            return 0 if run.status == "completed" else 1

        try:
            if args.no_lock:
                return _run_pipeline()
            else:
                lock = PipelineLock(project_path / "memory")
                with lock.acquire():
                    return _run_pipeline()
        except RuntimeError as e:
            print(f"⚠️  {e}")
            return 1
        except Exception as e:
            print(f"\n💥 Pipeline failed with error: {e}")
            import traceback

            traceback.print_exc()
            return 1

    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    exit(main())
