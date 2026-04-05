#!/bin/zsh
# ============================================
# Insight Curator - OpenClaw Skill 安装脚本
# ============================================
# 将 deploy/openclaw/ 中的源文件部署到 OpenClaw 运行时路径。
#
# 用法:
#   ./deploy/openclaw/install.sh          # 安装 Skill + env 模板
#   ./deploy/openclaw/install.sh --diff   # 仅显示 diff，不安装
#   ./deploy/openclaw/install.sh --force  # 覆盖已有文件（默认会提示确认）
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_SRC="$SCRIPT_DIR/insight-curator"
SKILL_TARGET="$HOME/.openclaw/workspace/skills/insight-curator"
ENV_EXAMPLE_TARGET="$HOME/.insight-curator.env.example"

MODE="${1:-install}"

# ---- 颜色 ----
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

info()  { echo "${GREEN}[✓]${NC} $1"; }
warn()  { echo "${YELLOW}[!]${NC} $1"; }
error() { echo "${RED}[✗]${NC} $1"; }

# ---- diff 模式 ----
if [[ "$MODE" == "--diff" ]]; then
    echo "=== SKILL.md ==="
    diff "$SKILL_SRC/SKILL.md" "$SKILL_TARGET/SKILL.md" 2>/dev/null || echo "(files differ or target missing)"
    echo ""
    echo "=== scripts/run_pipeline.sh ==="
    diff "$SKILL_SRC/scripts/run_pipeline.sh" "$SKILL_TARGET/scripts/run_pipeline.sh" 2>/dev/null || echo "(files differ or target missing)"
    echo ""
    echo "=== insight-curator.env.example ==="
    diff "$SCRIPT_DIR/insight-curator.env.example" "$ENV_EXAMPLE_TARGET" 2>/dev/null || echo "(files differ or target missing)"
    exit 0
fi

# ---- 安装 ----
echo "Insight Curator → OpenClaw Skill 安装"
echo "──────────────────────────────────────"
echo "源目录:   $SKILL_SRC"
echo "目标目录: $SKILL_TARGET"
echo ""

# 辅助函数：复制文件（非 --force 模式下若文件已存在且不同则提示确认）
copy_file() {
    local src="$1" dst="$2" label="$3"
    if [[ -f "$dst" ]] && [[ "$MODE" != "--force" ]]; then
        if ! diff -q "$src" "$dst" &>/dev/null; then
            warn "$label 已存在且内容不同"
            echo -n "  覆盖？[y/N] "
            read -r answer
            if [[ "$answer" != [yY] ]]; then
                warn "跳过 $label"
                return 0
            fi
        else
            info "$label 无变化，跳过"
            return 0
        fi
    fi
    cp "$src" "$dst"
    info "$label → $dst"
}

# 创建目标目录
mkdir -p "$SKILL_TARGET/scripts"

# 复制 SKILL.md
copy_file "$SKILL_SRC/SKILL.md" "$SKILL_TARGET/SKILL.md" "SKILL.md"

# 复制 wrapper 脚本
copy_file "$SKILL_SRC/scripts/run_pipeline.sh" "$SKILL_TARGET/scripts/run_pipeline.sh" "scripts/run_pipeline.sh"
chmod +x "$SKILL_TARGET/scripts/run_pipeline.sh"

# 复制 env 模板
copy_file "$SCRIPT_DIR/insight-curator.env.example" "$ENV_EXAMPLE_TARGET" "insight-curator.env.example"

# 检查实际 env 文件
echo ""
if [[ -f "$HOME/.insight-curator.env" ]]; then
    info "~/.insight-curator.env 已存在（不会覆盖）"
else
    warn "~/.insight-curator.env 不存在，请创建:"
    echo "  cp $ENV_EXAMPLE_TARGET ~/.insight-curator.env"
    echo "  chmod 600 ~/.insight-curator.env"
    echo "  vim ~/.insight-curator.env"
fi

echo ""
info "安装完成。详见 docs/OPENCLAW_SETUP.md"
