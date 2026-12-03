"""Распознавание речи с таймингами слов: локальный mlx-whisper (Apple Silicon)."""
import re
import sys

import numpy as np

DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
ACCURATE_MODEL = "mlx-community/whisper-large-v3-mlx"
DEFAULT_PROMPT = {
    # Подсказка с «эм», повторами и обрывами учит Whisper НЕ причёсывать речь — для монтажа нам нужны дубли.
    "uk": "Ну, е-е... Сьогодні я розповім, розповім про біологію. Клітини, ДНК, м'язи та здоров'я.",
}


def norm(text: str) -> str:
    t = text.lower().replace("’", "'").replace("ʼ", "'").replace("ё", "е")
    return re.sub(r"[^\w'-]", "", t).strip("-'")


def transcribe_words(audio: np.ndarray, model: str = DEFAULT_MODEL, language: str = "uk",
                     prompt: str = "", sr: int = 16000) -> list:
    try:
        import mlx_whisper
    except ImportError:
        sys.exit("Нет mlx_whisper. Запусти bin/setup.sh плагина и вызывай через его python.")
    print(f"распознаю {len(audio) / sr:.1f}s ({model})...", file=sys.stderr)
    res = mlx_whisper.transcribe(
        audio, path_or_hf_repo=model, language=language, word_timestamps=True,
        condition_on_previous_text=False,
        initial_prompt=(DEFAULT_PROMPT.get(language, "") + " " + prompt).strip(),
        temperature=0.0, verbose=None,
    )
    words = []
    for seg in res.get("segments", []):
        for w in seg.get("words", []):
            t = w["word"].strip()
            if not t:
                continue
            words.append({"text": t, "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3),
                          "prob": round(float(w.get("probability", 1.0)), 2)})
    return merge_split_words(words)


def merge_split_words(words):
    """Whisper рвёт слова на апострофе: «м» + «'яли» → «м'яли». Склеиваем обратно."""
    out = []
    for w in words:
        if out and re.match(r"^['’ʼ]", w["text"]):
            prev = out[-1]
            prev["text"] += "'" + w["text"][1:]
            prev["end"] = w["end"]
            prev["prob"] = round(min(prev["prob"], w["prob"]), 2)
        else:
            out.append(w)
    return out
