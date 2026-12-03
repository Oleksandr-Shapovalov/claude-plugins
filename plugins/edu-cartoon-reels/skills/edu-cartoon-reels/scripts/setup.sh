#!/bin/bash
# Один раз: локальное окружение Python для нарезки голоса. Ничего не ставит глобально.
# Всё ложится в <скилл>/.venv. Удалить = удалить папку .venv.
set -e
SKILL="$(cd "$(dirname "$0")/.." && pwd)"
cd "$SKILL"
PY=""
for v in python3.13 python3.12 python3.11 python3.10 python3.9 python3; do
  if command -v $v >/dev/null 2>&1 && $v -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then PY=$v; break; fi
done
[ -z "$PY" ] && { echo "Нужен Python 3.9+"; exit 1; }
[ -x .venv/bin/python ] || $PY -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q numpy scipy soundfile imageio-ffmpeg
echo "Готово: $SKILL/.venv ($(.venv/bin/python --version))"
echo "Нарезка голоса: $SKILL/.venv/bin/python $SKILL/scripts/split_voice.py <запись> <проект>"
