#!/usr/bin/env bash
# Окружение плагина video-studio. Один venv на все скиллы, лежит ВНЕ папки плагина
# (плагин при установке копируется в кэш Claude Code, а venv и модели должны переживать обновления).
#   bash bin/setup.sh            — базовое: mlx-whisper, numpy, playwright
#   bash bin/setup.sh --glyphs   — плюс генерация «материальных» букв для video-captions (тяжело, ~31 ГБ модель)
# Повторный запуск безопасен.
set -euo pipefail
HOME_DIR="${VIDEO_STUDIO_HOME:-$HOME/.local/share/video-studio}"
VENV="$HOME_DIR/venv"

command -v ffmpeg >/dev/null || { echo "Нет ffmpeg. Поставь: brew install ffmpeg" >&2; exit 1; }
command -v uv >/dev/null || { echo "Нет uv. Поставь: brew install uv" >&2; exit 1; }
[[ "$(uname -m)" == "arm64" && "$(uname -s)" == "Darwin" ]] || {
  echo "mlx-whisper работает только на Mac с Apple Silicon" >&2; exit 1; }

mkdir -p "$HOME_DIR"
[[ -x "$VENV/bin/python" ]] || uv venv -q --python 3.12 "$VENV"
uv pip install -q --python "$VENV/bin/python" mlx-whisper numpy playwright "opencv-python-headless<5"

if [[ "${1:-}" == "--glyphs" ]]; then
  uv pip install -q --python "$VENV/bin/python" mflux "rembg[cpu]" pillow
  echo "OK: mflux и rembg установлены"
  exit 0
fi

if [[ ! -d "/Applications/Google Chrome.app" ]]; then
  "$VENV/bin/python" -m playwright install chromium
fi

"$VENV/bin/python" - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download("mlx-community/whisper-large-v3-turbo")
print("model ready")
PY
echo "OK: $VENV/bin/python"
