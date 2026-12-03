#!/usr/bin/env python3
"""Чистовая нарезка говорящего видео по расшифровке: дубли, запинки, паузы и вдохи.

  PY cut.py plan   VIDEO -o edl.json [--prompt "терміни"] [--model REPO] [--thr -40] ...
  PY cut.py render edl.json -o 01_cut.mov [--range A-B]
  PY cut.py verify 01_cut.mov [--edl edl.json]

plan   — распознаёт слова (mlx-whisper), помечает лишнее (keep=false + reason), печатает план.
         Агент правит keep/reason в edl.json и при необходимости параметры в "params".
render — заново строит отрезки из keep-флагов + громкости, режет видео по сетке кадров,
         звук режет отдельно с микрофейдами 8 мс на каждой склейке (без щелчков).
verify — распознаёт готовый ролик и ищет повторы, длинные паузы и подозрительные склейки.
"""
import argparse
import json
import re
import sys
import tempfile
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import asr, media  # noqa: E402

DEFAULTS = {
    "thr_db": None,       # тише этого — тишина (dBFS). None = авто: уровень шума комнаты + 8 dB
    "min_gap": 0.18,      # паузы короче — оставляем (это ритм речи, а не пауза)
    "pad_before": 0.05,   # запас до начала звука
    "pad_after": 0.08,    # запас после конца звука
    "max_extend": 0.25,   # насколько можно продлить слово по громкости за границу Whisper
    "take_gap": 0.45,     # пауза, после которой начинается новый «заход» (кандидат на дубль)
    "retake_sim": 0.6,    # сходство начала заходов, чтобы считать их дублями
    "lookahead": 3,       # сколько следующих заходов сравнивать
}

FILLER = re.compile(r"^(е+|е-е+|еге|ем+|е+м|м+|мм+|а-а+|ее+|ну-у+|ммм)$")
# Короткие слова, которые законно повторяются подряд не бывают почти никогда, а заикание — часто.
SENT_END = re.compile(r"[.!?…]$")


# ---------------------------------------------------------------- план

def utterances(words, take_gap):
    """Разбивка на «заходы»: по паузам и концам предложений."""
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and (w["start"] - words[cur[-1]]["end"] > take_gap or SENT_END.search(words[cur[-1]]["text"])):
            out.append(cur)
            cur = []
        cur.append(i)
    if cur:
        out.append(cur)
    return out


def mark(words, idx, reason):
    for i in idx:
        if words[i]["keep"]:
            words[i]["keep"] = False
            words[i]["reason"] = reason


def find_retakes(words, utts, sim_thr, lookahead):
    """Правило «берём последний полный дубль»: если заход A начинается так же, как один из следующих
    заходов B, то A — неудачная попытка, вырезаем его (и мусор между A и B)."""
    toks = [[asr.norm(words[i]["text"]) for i in u] for u in utts]
    for a in range(len(utts)):
        ta = [t for t in toks[a] if t]
        if not ta or not words[utts[a][0]]["keep"]:
            continue
        for b in range(a + 1, min(len(utts), a + 1 + lookahead)):
            tb = [t for t in toks[b] if t]
            if not tb:
                continue
            k = min(len(ta), len(tb))
            head = min(2, k)
            same_head = ta[:head] == tb[:head]
            sim = SequenceMatcher(None, ta, tb[:len(ta) + 1]).ratio()
            prefix = len(ta) <= len(tb) and tb[:len(ta)] == ta
            if (same_head and sim >= sim_thr) or prefix:
                between = [i for m in range(a + 1, b) for i in utts[m]]
                # Между дублями могут быть короткие обрывки («ой», «зараз») — их тоже убираем,
                # но длинный содержательный кусок между — значит это не дубль.
                if len(between) > 4:
                    continue
                mark(words, utts[a], f"дубль → повторён в {words[utts[b][0]]['start']:.2f}s")
                mark(words, between, "мусор между дублями")
                break


def find_stutters(words):
    """Повтор 1–4 слов подряд внутри фразы («це це», «я хочу я хочу сказати») — убираем первую копию."""
    idx = [i for i, w in enumerate(words) if w["keep"]]
    toks = [asr.norm(words[i]["text"]) for i in idx]
    k = 0
    while k < len(idx):
        hit = False
        for n in (4, 3, 2, 1):
            if k + 2 * n <= len(idx) and toks[k:k + n] == toks[k + n:k + 2 * n] and all(toks[k:k + n]):
                mark(words, idx[k:k + n], f"повтор «{' '.join(toks[k:k + n])}»")
                k += n
                hit = True
                break
        if not hit:
            k += 1


def find_fillers(words):
    for w in words:
        if w["keep"] and FILLER.match(asr.norm(w["text"])):
            w["keep"], w["reason"] = False, "слово-паразит"


def plan(args):
    video = args.video.resolve()
    info = media.probe(video)
    if not info["has_audio"]:
        media.die("в видео нет звука — резать по речи нечего")
    audio = media.decode_audio(video)
    if args.words and args.words.exists():
        words = json.loads(args.words.read_text())
    else:
        words = asr.transcribe_words(audio, args.model, prompt=args.prompt)
    if not words:
        media.die("речь не распознана")
    for w in words:
        w["keep"], w["reason"] = True, ""
    p = dict(DEFAULTS)
    for k in DEFAULTS:
        v = getattr(args, k, None)
        if v is not None:
            p[k] = v
    utts = utterances(words, p["take_gap"])
    find_fillers(words)
    find_retakes(words, utts, p["retake_sim"], p["lookahead"])
    find_stutters(words)

    edl = {"version": 1, "video": str(video), "fps": info["fps"], "fps_str": info["fps_str"],
           "duration": info["dur"], "model": args.model, "params": p, "words": words}
    out = args.out or video.with_name(video.stem + ".edl.json")
    out.write_text(json.dumps(edl, ensure_ascii=False, indent=1))
    db = media.frame_db(audio)
    segs = build_segments(words, db, p, info["fps"], info["dur"])
    print_plan(words, utts, segs, info["dur"])
    thr = p["thr_db"] if p["thr_db"] is not None else auto_threshold(db)
    print(f"Порог тишины: {thr:.1f} dB ({'авто' if p['thr_db'] is None else 'вручную'}), "
          f"шум комнаты ≈ {np.percentile(db, 10):.1f} dB")
    print(f"\nOK: {out}")


def print_plan(words, utts, segs, dur):
    print("План (−[слово]− вырезается, причина справа):")
    for u in utts:
        parts, reasons = [], []
        for i in u:
            w = words[i]
            if w["keep"]:
                parts.append(w["text"] + ("?" if w.get("prob", 1) < 0.5 else ""))
            else:
                parts.append(f"−[{w['text']}]−")
                if w["reason"] and w["reason"] not in reasons:
                    reasons.append(w["reason"])
        line = f"{words[u[0]]['start']:7.2f}  {' '.join(parts)}"
        print(line + (f"    ← {'; '.join(reasons)}" if reasons else ""))
    kept = sum(e - s for s, e in segs)
    print(f"\nДлительность: {dur:.1f}s → {kept:.1f}s, отрезков: {len(segs)}, "
          f"вырезано слов: {sum(not w['keep'] for w in words)}")


# ---------------------------------------------------------------- отрезки

def auto_threshold(db):
    """Шум комнаты = 10-й перцентиль громкости; тишиной считаем всё, что не громче шума на 8 dB."""
    floor = float(np.percentile(db, 10))
    return float(np.clip(floor + 8, -48, -28))


def build_segments(words, db, p, fps, dur):
    """keep-слова → подрезаем тихие хвосты внутри слов (Whisper часто прячет паузу в слово) →
    продлеваем по громкости, если Whisper обрезал звук → склеиваем короткие паузы → запасы → сетка кадров."""
    nf = len(db)
    thr = p["thr_db"] if p.get("thr_db") is not None else auto_threshold(db)
    loud = db > thr
    quiet_min = int(0.12 / media.HOP_S)
    ext = int(p["max_extend"] / media.HOP_S)
    cut_iv = [(w["start"], w["end"]) for w in words if not w["keep"]]

    def blocked(t0, t1):
        return any(a < t1 and b > t0 for a, b in cut_iv)

    isl = []
    for w in words:
        if not w["keep"]:
            continue
        s, e = int(w["start"] / media.HOP_S), min(nf - 1, int(w["end"] / media.HOP_S))
        if e <= s:
            e = s + 1
        on = np.where(loud[s:e + 1])[0]
        if len(on):
            if on[0] >= quiet_min:          # тихое начало «слова» — это пауза перед ним
                s += int(on[0])
            if (e - s) - on[-1] >= quiet_min:
                e = s + int(on[-1])
        k = 0
        while k < ext and e + 1 < nf and loud[e + 1] and not blocked(e * media.HOP_S, (e + 1) * media.HOP_S):
            e += 1
            k += 1
        k = 0
        while k < ext and s - 1 >= 0 and loud[s - 1] and not blocked((s - 1) * media.HOP_S, s * media.HOP_S):
            s -= 1
            k += 1
        isl.append([s * media.HOP_S, e * media.HOP_S])
    if not isl:
        return []
    isl.sort()
    merged = [isl[0]]
    for s, e in isl[1:]:
        if s - merged[-1][1] < p["min_gap"] and not blocked(merged[-1][1], s):
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    segs = []
    for s, e in merged:
        s2, e2 = max(0.0, s - p["pad_before"]), min(dur, e + p["pad_after"])
        # Запас не должен залезать в вырезанное слово
        for a, b in cut_iv:
            if a < s and b > s2:
                s2 = max(s2, b)
            if b > e and a < e2:
                e2 = min(e2, a)
        segs.append([s2, e2])
    segs.sort()
    out = []
    for s, e in segs:
        if out and s <= out[-1][1] + 0.5 / fps:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    # Сетка кадров: видео и звук режутся в одних и тех же точках → нет рассинхрона на сотне склеек
    snapped = []
    for s, e in out:
        fs, fe = int(np.floor(s * fps + 1e-6)), int(np.ceil(e * fps - 1e-6))
        if fe > fs:
            snapped.append((fs / fps, fe / fps))
    final = []
    for s, e in snapped:
        if final and s <= final[-1][1]:
            final[-1] = (final[-1][0], max(final[-1][1], e))
        else:
            final.append((s, e))
    return final


# ---------------------------------------------------------------- рендер

def render(args):
    edl = json.loads(args.edl.read_text())
    video = Path(edl["video"])
    info = media.probe(video)
    fps, fps_str = info["fps"], info["fps_str"]
    p = {**DEFAULTS, **edl.get("params", {})}
    db = media.frame_db(media.decode_audio(video))
    segs = build_segments(edl["words"], db, p, fps, info["dur"])
    if args.range:
        a, b = (float(x) for x in args.range.split("-"))
        segs = [(max(s, a), min(e, b)) for s, e in segs if e > a and s < b]
    if not segs:
        media.die("после нарезки ничего не осталось")
    out = args.out or video.with_name(video.stem + "_cut.mov")

    # Звук: 48 кГц стерео, режем numpy-ем по тем же отрезкам + микрофейды
    sr = 48000
    ch = max(1, min(2, info["audio_ch"] or 1))
    a = media.decode_audio(video, sr=sr, ch=ch)
    if a.ndim == 1:
        a = a[:, None]
    fade = int(0.008 * sr)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    pieces = []
    for s, e in segs:
        n = int(round((e - s) * fps)) * sr / fps  # длина ровно в кадрах
        i0 = int(round(s * sr))
        seg = a[i0:i0 + int(round(n))].copy()
        if len(seg) < int(round(n)):
            seg = np.vstack([seg, np.zeros((int(round(n)) - len(seg), seg.shape[1]), np.float32)])
        if len(seg) > 2 * fade:
            seg[:fade] *= ramp
            seg[-fade:] *= ramp[::-1]
        pieces.append(seg)
    cut_audio = np.vstack(pieces)

    expr = "+".join(f"between(n\\,{int(round(s * fps))}\\,{int(round(e * fps)) - 1})" for s, e in segs)
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "a.wav"
        media.write_wav(wav, cut_audio, sr)
        sel = Path(td) / "select.txt"
        # Выражение может быть длинным — передаём фильтр файлом
        sel.write_text(f"[0:v]fps={fps_str},select='{expr}',setpts=N/FRAME_RATE/TB,format=yuv420p[v]")
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", video, "-i", wav,
               "-/filter_complex", sel, "-map", "[v]", "-map", "1:a",
               "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf), "-r", fps_str,
               *media.color_args(info), "-c:a", "pcm_s24le", "-shortest", out]
        print(f"рендер {len(segs)} отрезков → {out.name} ...", file=sys.stderr)
        media.run(cmd, "ffmpeg render")
    total = sum(e - s for s, e in segs)
    cuts = []
    t = 0.0
    for s, e in segs:
        t += e - s
        cuts.append(round(t, 3))
    side = out.with_suffix(".cuts.json")
    side.write_text(json.dumps({"source": str(video), "segments": segs, "joins": cuts[:-1]}, indent=1))
    print(f"OK: {out}  ({info['dur']:.1f}s → {total:.1f}s, склеек: {len(segs) - 1})")


# ---------------------------------------------------------------- проверка

def verify(args):
    video = args.video.resolve()
    audio = media.decode_audio(video)
    words = asr.transcribe_words(audio, args.model, prompt=args.prompt)
    if not words:
        media.die("в готовом ролике не распознана речь")
    side = video.with_suffix(".cuts.json")
    joins = json.loads(side.read_text())["joins"] if side.exists() else []
    toks = [asr.norm(w["text"]) for w in words]
    issues = []
    for n in (4, 3, 2, 1):
        for k in range(len(toks) - 2 * n + 1):
            if toks[k:k + n] == toks[k + n:k + 2 * n] and all(toks[k:k + n]):
                issues.append((words[k]["start"], f"повтор «{' '.join(toks[k:k + n])}»"))
    for a, b in zip(words, words[1:]):
        if b["start"] - a["end"] > args.max_pause:
            issues.append((a["end"], f"пауза {b['start'] - a['end']:.2f}s после «{a['text']}»"))
    for j in joins:
        near = [w for w in words if w["start"] - 0.15 <= j <= w["end"] + 0.15]
        for w in near:
            if w["prob"] < 0.45 or (w["end"] - w["start"]) < 0.07:
                issues.append((j, f"склейка {j:.2f}s: «{w['text']}» звучит обрезанно (prob {w['prob']})"))
    if words[0]["start"] > 0.4:
        issues.append((0, f"тишина в начале {words[0]['start']:.2f}s"))
    dur = len(audio) / 16000
    if dur - words[-1]["end"] > 0.6:
        issues.append((words[-1]["end"], f"хвост после последнего слова {dur - words[-1]['end']:.2f}s"))

    print("Текст готового ролика:")
    print(" ".join(w["text"] for w in words))
    print()
    if issues:
        print(f"Найдено {len(issues)} мест для проверки:")
        for t, msg in sorted(set(issues)):
            print(f"  {t:7.2f}s  {msg}")
    else:
        print("Проблем не найдено: нет повторов, длинных пауз и обрезанных слов на склейках.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan")
    a.add_argument("video", type=Path)
    a.add_argument("-o", "--out", type=Path)
    a.add_argument("--model", default=asr.DEFAULT_MODEL)
    a.add_argument("--prompt", default="")
    a.add_argument("--words", type=Path, help="готовый список слов (json), чтобы не распознавать заново")
    for k, v in DEFAULTS.items():
        a.add_argument("--" + k.replace("_", "-"), dest=k, type=float if v is None else type(v), default=None,
                       help=f"по умолчанию {'авто' if v is None else v}")
    r = sub.add_parser("render")
    r.add_argument("edl", type=Path)
    r.add_argument("-o", "--out", type=Path)
    r.add_argument("--crf", type=int, default=12, help="промежуточное качество, 12 ≈ без потерь на глаз")
    r.add_argument("--range", help="A-B секунд исходника — отрендерить кусок")
    v = sub.add_parser("verify")
    v.add_argument("video", type=Path)
    v.add_argument("--model", default=asr.DEFAULT_MODEL)
    v.add_argument("--prompt", default="")
    v.add_argument("--max-pause", type=float, default=0.35)
    args = ap.parse_args()
    {"plan": plan, "render": render, "verify": verify}[args.cmd](args)


if __name__ == "__main__":
    main()
