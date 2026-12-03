#!/usr/bin/env bash
# Обновляет бэкап глобальных настроек Claude Code в этом репозитории.
set -euo pipefail
cd "$(dirname "$0")"
cp ~/.claude/CLAUDE.md CLAUDE.md
cp ~/.claude/settings.json settings.json
mkdir -p agents && cp ~/.claude/agents/*.md agents/ 2>/dev/null || true
git -C .. status --short config
