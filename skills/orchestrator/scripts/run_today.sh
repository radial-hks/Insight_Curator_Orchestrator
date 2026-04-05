#!/bin/bash
# Run the Insight Curator daily pipeline

set -e

cd "$(dirname "$0")/../../.."

# Load environment
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Run pipeline
python main.py --run "$@"
