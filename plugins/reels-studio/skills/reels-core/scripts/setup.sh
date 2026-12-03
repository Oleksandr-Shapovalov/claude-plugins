#!/bin/bash
# Один раз: окружение Python для нарезки голоса и палитр. Ничего не ставит глобально.
# По умолчанию ~/.reels-studio/.venv (вне папки плагина, чтобы переживать обновления). Другое место: REELS_VENV=/путь bash setup.sh
set -e
VENV="${REELS_VENV:-$HOME/.reels-studio/.venv}"
PY=""
for v in python3.13 python3.12 python3.11 python3.10 python3.9 python3; do
  if command -v $v >/dev/null 2>&1 && $v -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then PY=$v; break; fi
done
[ -z "$PY" ] && { echo "Нужен Python 3.9+"; exit 1; }
mkdir -p "$(dirname "$VENV")"
[ -x "$VENV/bin/python" ] || $PY -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q numpy scipy soundfile imageio-ffmpeg pillow
echo "Готово: $VENV ($("$VENV/bin/python" --version))"
echo "Запуск скриптов с зависимостями: bash $(cd "$(dirname "$0")" && pwd)/py.sh <скрипт.py> ..."
