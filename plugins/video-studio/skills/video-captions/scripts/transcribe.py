#!/usr/bin/env python3
"""Видео -> captions.json: слова с таймингами, акустические метрики, черновик фраз и акцентов.

Запуск (из корня скилла):
  ~/.local/share/video-studio/venv/bin/python scripts/transcribe.py VIDEO -o captions.json [--prompt "терміни"] [--model REPO]
           [--max-words 4] [--max-chars 22] [--accent-share 0.12]

Что делает:
  1. ffmpeg декодирует звук в 16 кГц моно.
  2. mlx-whisper распознаёт украинскую речь с таймингами слов.
  3. Для слов после паузы уточняет начало по росту энергии (Whisper часто ставит его рано/поздно).
  4. Считает для каждого слова громкость, высоту голоса и растянутость, сводит в score
     (робастный z-score относительно этого же спикера).
  5. Режет слова на фразы и помечает кандидатов в акценты (emphasis: true, emphasis_source: "auto").
Агент потом правит текст и акценты руками — см. references/captions-format.md.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 16000
HOP = 160          # 10 мс
WIN = 640          # 40 мс
DEFAULT_MODEL = "mlx-community/whisper-large-v3-turbo"
DEFAULT_PROMPT = "Привіт! Сьогодні розповім про біологію, клітини та здоров'я."

# Служебные слова, которые не делаем акцентами автоматически.
STOP = set("""
і й та а але або чи що це як так ну ось от ще вже навіть тільки лише теж також бо
в у на з із зі до від по за про для при над під між через без після перед біля
я ти він вона воно ми ви вони мене тебе його її нас вас їх мені тобі йому їй нам вам їм
мій моя моє мої твій твоя наш наша ваш ваша їхній свій своя цей ця ці той та ті
є був була було були буде будуть бути не ні же ж би б то де коли тому щоб якщо який яка яке які
""".split())


def ffmpeg_audio(video: Path) -> np.ndarray:
    if not shutil.which("ffmpeg"):
        sys.exit("Нет ffmpeg в PATH (brew install ffmpeg)")
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0 or not r.stdout:
        sys.exit(f"ffmpeg не смог достать звук из {video}:\n{r.stderr.decode()[-600:]}")
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def frame_db(audio: np.ndarray) -> np.ndarray:
    n = max(1, (len(audio) - WIN) // HOP + 1)
    idx = np.arange(WIN)[None, :] + HOP * np.arange(n)[:, None]
    frames = audio[np.clip(idx, 0, len(audio) - 1)]
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-10)
    return 20 * np.log10(rms + 1e-10)


def frame_f0(audio: np.ndarray, db: np.ndarray, floor_db: float) -> np.ndarray:
    """Грубая оценка F0 автокорреляцией (75–400 Гц). NaN там, где тишина или нет голоса."""
    n = len(db)
    f0 = np.full(n, np.nan)
    lo, hi = SR // 400, SR // 75
    win = np.hanning(WIN)
    for i in np.where(db > floor_db + 15)[0]:
        seg = audio[i * HOP:i * HOP + WIN]
        if len(seg) < WIN:
            continue
        seg = (seg - seg.mean()) * win
        spec = np.fft.rfft(seg, 2 * WIN)
        ac = np.fft.irfft(np.abs(spec) ** 2)[:WIN]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.45:
            f0[i] = SR / lag
    return f0


def robust_z(x: np.ndarray) -> np.ndarray:
    ok = ~np.isnan(x)
    out = np.zeros_like(x)
    if ok.sum() < 3:
        return out
    med = np.median(x[ok])
    mad = np.median(np.abs(x[ok] - med)) * 1.4826 or (np.std(x[ok]) or 1.0)
    out[ok] = (x[ok] - med) / mad
    return np.clip(out, -4, 4)


def letters(text: str) -> str:
    return re.sub(r"[^\w'ʼ’-]", "", text.lower()).replace("’", "'").replace("ʼ", "'")


def refine_onsets(words, db, floor_db):
    """Сдвигает начало слова к реальному росту энергии, но только если перед словом была пауза."""
    nf = len(db)
    for i, w in enumerate(words):
        gap = w["start"] - words[i - 1]["end"] if i else w["start"]
        if gap < 0.12:
            continue
        a = max(0, int((w["start"] - 0.15) * 100))
        b = min(nf - 1, int((w["start"] + 0.15) * 100))
        if b <= a:
            continue
        peak = db[a:min(nf, int(w["end"] * 100) + 1)].max(initial=floor_db)
        thr = floor_db + (peak - floor_db) * 0.35
        above = np.where(db[a:b + 1] > thr)[0]
        if len(above):
            new = (a + above[0]) / 100.0
            prev_end = words[i - 1]["end"] if i else 0.0
            w["start"] = round(max(prev_end, min(new, w["end"] - 0.05)), 3)


def acoustic_scores(words, db, f0):
    loud, pitch, stretch = [], [], []
    for w in words:
        a, b = int(w["start"] * 100), max(int(w["start"] * 100) + 1, int(w["end"] * 100))
        seg_db = db[a:b]
        seg_f0 = f0[a:b]
        loud.append(float(np.percentile(seg_db, 90)) if len(seg_db) else np.nan)
        v = seg_f0[~np.isnan(seg_f0)]
        pitch.append(float(np.percentile(v, 90)) if len(v) >= 3 else np.nan)
        n = max(1, len(letters(w["text"])))
        stretch.append((w["end"] - w["start"]) / n)
    L, P, S = (robust_z(np.array(v, dtype=float)) for v in (loud, pitch, stretch))
    for w, l, p, s, lv, pv in zip(words, L, P, S, loud, pitch):
        w["metrics"] = {
            "loud_db": None if np.isnan(lv) else round(lv, 1),
            "f0_hz": None if np.isnan(pv) else round(pv),
            "z_loud": round(float(l), 2), "z_pitch": round(float(p), 2), "z_stretch": round(float(s), 2),
        }
        w["score"] = round(float(0.5 * l + 0.3 * p + 0.2 * s), 2)


def group_phrases(words, max_words, max_chars, gap_break=0.35):
    phrases, cur = [], []
    for i, w in enumerate(words):
        if cur:
            text_len = len(" ".join(x["text"] for x in cur + [w]))
            gap = w["start"] - cur[-1]["end"]
            hard = gap > gap_break or re.search(r"[.!?…]$", cur[-1]["text"])
            if hard or len(cur) >= max_words or text_len > max_chars:
                carry = []
                # Мягкий разрыв: не оставляем висячие служебные слова (і, в, на, що...) в конце фразы
                while not hard and len(cur) > 1 and letters(cur[-1]["text"]) in STOP \
                        and not re.search(r"[,;:—]$", cur[-1]["text"]):
                    carry.insert(0, cur.pop())
                phrases.append(cur)
                cur = carry
        cur.append(w)
        # Запятая — мягкая граница: режем, если фраза уже не короткая.
        if re.search(r"[,;:—]$", w["text"]) and len(cur) >= 2:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    return phrases


def mark_accents(phrases, share):
    words = [w for ph in phrases for w in ph]
    cand = [w for w in words if letters(w["text"]) not in STOP and len(letters(w["text"])) >= 4]
    k = max(1, round(len(words) * share)) if cand else 0
    top = sorted(cand, key=lambda w: -w["score"])[:k]
    chosen = set()
    for w in top:
        ph = next(p for p in phrases if w in p)
        if any(id(x) in chosen for x in ph) or w["score"] < 0.8:
            continue  # не больше одного акцента на фразу и только заметно выделенные
        chosen.add(id(w))
    for w in words:
        w["emphasis"] = id(w) in chosen
        if w["emphasis"]:
            w["emphasis_source"] = "auto"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=None, help="по умолчанию <video>.captions.json")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--prompt", default="", help="термины/имена из видео: улучшают распознавание")
    ap.add_argument("--max-words", type=int, default=4)
    ap.add_argument("--max-chars", type=int, default=22)
    ap.add_argument("--accent-share", type=float, default=0.12, help="доля слов-кандидатов в акценты")
    args = ap.parse_args()

    if not args.video.exists():
        sys.exit(f"Нет файла {args.video}")
    out = args.out or args.video.with_suffix(".captions.json")

    try:
        import mlx_whisper
    except ImportError:
        sys.exit("Нет mlx_whisper. Запусти ../../bin/setup.sh и вызывай через ~/.local/share/video-studio/venv/bin/python")

    audio = ffmpeg_audio(args.video)
    duration = len(audio) / SR
    print(f"audio: {duration:.1f}s, распознаю ({args.model})...", file=sys.stderr)
    res = mlx_whisper.transcribe(
        audio, path_or_hf_repo=args.model, language="uk", word_timestamps=True,
        condition_on_previous_text=False, initial_prompt=(DEFAULT_PROMPT + " " + args.prompt).strip(),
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
    if not words:
        sys.exit("Речь не распознана: пустой результат. Проверь звук в видео.")

    db = frame_db(audio)
    floor_db = float(np.percentile(db, 10))
    refine_onsets(words, db, floor_db)
    f0 = frame_f0(audio, db, floor_db)
    acoustic_scores(words, db, f0)
    phrases = group_phrases(words, args.max_words, args.max_chars)
    mark_accents(phrases, args.accent_share)

    data = {
        "version": 1,
        "video": str(args.video.resolve()),
        "language": "uk",
        "duration": round(duration, 3),
        "model": args.model,
        "phrases": [{"words": ph} for ph in phrases],
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))

    # Краткая сводка для агента: текст по фразам, акценты в [скобках], сомнительные слова с ?
    print(f"OK: {out}  ({len(words)} слов, {len(phrases)} фраз)")
    for i, ph in enumerate(phrases):
        txt = " ".join(("[" + w["text"] + "]") if w["emphasis"] else
                       (w["text"] + ("?" if w["prob"] < 0.5 else "")) for w in ph)
        print(f"{i:3d} {ph[0]['start']:6.2f}  {txt}")


if __name__ == "__main__":
    main()
