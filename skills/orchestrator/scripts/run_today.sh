#!/bin/bash
# Run the Insight Curator daily pipeline

set -e

cd "$(dirname "$0")/../.."

# Load environment
if [ -f .env ]; then
    echo "Loading environment from .env"
    export $(cat .env | grep -v '^#' | xargs)
fi

# Run pipeline
python skills/orchestrator/scripts/run_pipeline.py "$@"
