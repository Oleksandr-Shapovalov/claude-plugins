#!/bin/bash
# Запускает скрипт reels-core через окружение из setup.sh: bash py.sh split_voice.py rec.ogg proj
VENV="${REELS_VENV:-$HOME/.reels-studio/.venv}"
DIR="$(cd "$(dirname "$0")" && pwd)"
[ -x "$VENV/bin/python" ] || { echo "Нет окружения $VENV. Сначала: bash $DIR/setup.sh"; exit 1; }
SCRIPT="$1"; shift
exec "$VENV/bin/python" "$DIR/$SCRIPT" "$@"
