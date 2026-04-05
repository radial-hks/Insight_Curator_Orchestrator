#!/bin/zsh
set -euo pipefail

# Load env (needed when run via cron or OpenClaw where ~/.zshrc is not sourced)
[[ -f "$HOME/.insight-curator.env" ]] && source "$HOME/.insight-curator.env"

# PROJECT_DIR: env var > auto-detect from script location (4 levels up from scripts/)
PROJECT_DIR="${INSIGHT_PROJECT_DIR:-$(cd "$(dirname "$0")/../../../.." && pwd)}"

cd "$PROJECT_DIR"
source .venv/bin/activate

# Run pipeline with all passed arguments
python main.py "$@"
rc=$?

# If this was a --run and it succeeded, print the generated brief to stdout
if [[ $rc -eq 0 ]] && echo "$*" | grep -q -- "--run"; then
    TODAY=$(date +%Y-%m-%d)
    OBSIDIAN_ROOT="${INSIGHT_OBSIDIAN_ROOT/#\~/$HOME}"
    BRIEF="$OBSIDIAN_ROOT/Agent_Inbox/Daily_Brief_$TODAY.md"
    if [[ -f "$BRIEF" ]]; then
        echo ""
        echo "--- Generated Brief ---"
        # Strip YAML frontmatter (lines between first two ---)
        awk 'BEGIN{c=0} /^---$/{c++; next} c>=2{print}' "$BRIEF"
    fi
fi

exit $rc
