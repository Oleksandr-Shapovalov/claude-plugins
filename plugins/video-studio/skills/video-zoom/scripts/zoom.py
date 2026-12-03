#!/usr/bin/env python3
"""Зумы на акцентах: камера мягко «наезжает» на слове, которое выделено голосом или по смыслу,
и возвращается в конце фразы. Моменты берутся из captions.json (emphasis: true) — тех же акцентов,
что выделяет субтитр, — плюс (опционально) из громких слов по score.

  PY zoom.py VIDEO --captions captions.json --plan                 — только показать, где будут зумы
  PY zoom.py VIDEO --captions captions.json -o 04_zoom.mov [--mode smooth|punch] [--strength 0.1]
  PY zoom.py VIDEO --captions captions.json --preview -o /abs/work/zoom_preview   — кадры ДО|НА ЗУМЕ
  PY zoom.py VIDEO --times 8.8,13.3 -o out.mov                     — вручную, без captions.json

Режимы: smooth — плавный наезд 0.22 с и плавный возврат 0.35 с (спокойно, «дорого»);
punch — резкий скачок крупности на слове и обратно в конце фразы (динамично, как в рилс-блогах).
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import media  # noqa: E402

MODES = {"smooth": (0.22, 0.35), "punch": (0.001, 0.001)}


def events_from_captions(caps, loud, min_gap, max_hold):
    cands = []
    for ph in caps["phrases"]:
        ws = ph["words"]
        for w in ws:
            if w.get("emphasis") or (loud is not None and w.get("score", 0) >= loud):
                t0 = max(0.0, w["start"] - 0.06)
                t1 = max(w["end"] + 0.35, min(ws[-1]["end"] + 0.1, t0 + max_hold))
                cands.append({"t0": t0, "t1": t1, "word": w["text"], "score": w.get("score", 0),
                              "emph": bool(w.get("emphasis"))})
    # Не чаще одного зума в min_gap секунд; при конфликте — акцент важнее громкости, потом выше score
    cands.sort(key=lambda e: (not e["emph"], -e["score"]))
    chosen = []
    for e in cands:
        if all(e["t0"] > c["t1"] + min_gap or e["t1"] < c["t0"] - min_gap for c in chosen):
            chosen.append(e)
    return sorted(chosen, key=lambda e: e["t0"])


def zoom_expr(events, strength, rin, rout, alternate=True):
    """z(t) = 1 + Σ A·min(вход, выход); вход — easeOutCubic, выход — smoothstep. Переменная it — время кадра."""
    terms = []
    for i, e in enumerate(events):
        a = strength * (0.75 if alternate and i % 2 else 1.0)   # чередуем крупность — меньше однообразия
        e["amount"] = round(a, 3)
        s_in = f"clip((it-{e['t0']:.3f})/{rin},0,1)"
        s_out = f"clip(({e['t1']:.3f}-it)/{rout},0,1)"
        terms.append(f"{a:.4f}*min(1-pow(1-{s_in},3),{s_out}*{s_out}*(3-2*{s_out}))")
    return "1+" + "+".join(terms) if terms else "1"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video", type=Path)
    ap.add_argument("--captions", type=Path, help="captions.json того же (уже нарезанного) видео")
    ap.add_argument("--times", help="вручную: моменты зума через запятую (секунды)")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--mode", choices=list(MODES), default="smooth")
    ap.add_argument("--strength", type=float, default=0.10, help="0.10 = крупнее на 10%%; больше 0.18 — грубо")
    ap.add_argument("--loud", type=float, help="также зумить громкие слова со score ≥ этого (1.5 — заметно громкие)")
    ap.add_argument("--min-gap", type=float, default=2.5, help="минимум секунд между зумами")
    ap.add_argument("--max-hold", type=float, default=1.6, help="максимум секунд на одном зуме")
    ap.add_argument("--center", default="0.5,0.38", help="точка, к которой зумим (доли кадра): лицо обычно 0.38")
    ap.add_argument("--plan", action="store_true", help="только напечатать план зумов")
    ap.add_argument("--preview", action="store_true", help="кадры ДО|НА ЗУМЕ для каждого момента")
    ap.add_argument("--crf", type=int, default=12)
    a = ap.parse_args()

    info = media.probe(a.video)
    if a.times:
        events = [{"t0": float(t), "t1": float(t) + 1.2, "word": "", "score": 0, "emph": True}
                  for t in a.times.split(",")]
    elif a.captions:
        events = events_from_captions(json.loads(a.captions.read_text()), a.loud, a.min_gap, a.max_hold)
    else:
        media.die("нужен --captions captions.json или --times")
    rin, rout = MODES[a.mode]
    expr = zoom_expr(events, a.strength, rin, rout)
    print(f"Зумов: {len(events)} ({a.mode}, +{a.strength * 100:.0f}%):")
    for e in events:
        print(f"  {e['t0']:6.2f}–{e['t1']:6.2f}s  +{e['amount'] * 100:.0f}%  «{e['word']}»"
              f"{'' if e['emph'] else '  (громкость)'}")
    if a.plan or not events:
        return

    cx, cy = (float(v) for v in a.center.split(","))
    W, H = info["w"], info["h"]
    # Апскейл ×2 перед zoompan: он округляет координаты до целых пикселей — на ×2 дрожание незаметно,
    # и на наезде остаётся детализация.
    vf = (f"scale={W * 2}:{H * 2}:flags=lanczos,"
          f"zoompan=z='{expr}':x='iw*{cx}-iw/zoom*{cx}':y='ih*{cy}-ih/zoom*{cy}'"
          f":d=1:s={W}x{H}:fps={info['fps_str']},format=yuv420p")

    if a.preview:
        out_dir = a.out or a.video.parent / "zoom_preview"
        out_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as td:
            pairs = []
            for e in events[:6]:
                t = (e["t0"] + e["t1"]) / 2
                z = 1 + e["amount"]
                p = Path(td) / f"{t:.2f}.png"
                # Статичный кадр с той же крупностью, что будет на пике зума
                zf = (f"crop=iw/{z}:ih/{z}:(iw-iw/{z})*{cx}:(ih-ih/{z})*{cy},"
                      f"scale={W}:{H}:flags=lanczos")
                media.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", a.video, "-frames:v", "1",
                           "-filter_complex", f"[0:v]split[a][b];[b]{zf}[z];[a][z]hstack", str(p)],
                          "ffmpeg preview")
                pairs.append(p)
            sheet = media.frames_sheet(pairs, out_dir / f"zoom_{a.mode}.png", width=540)
        print(f"SHEET: {sheet}  (в каждой паре слева без зума, справа на зуме)")
        return

    out = a.out or a.video.with_name(a.video.stem + "_zoom.mov")
    with tempfile.TemporaryDirectory() as td:
        fs = Path(td) / "f.txt"
        fs.write_text(f"[0:v]{vf}[v]")
        acodec = ["-c:a", "copy"] if out.suffix.lower() == ".mov" else ["-c:a", "aac", "-b:a", "320k"]
        media.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-/filter_complex", fs, "-map", "[v]",
                   "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
                   *media.color_args(info), *acodec, out], "ffmpeg zoom")
    o = media.probe(out)
    print(f"OK: {out}  ({o['dur']:.2f}s, исходник {info['dur']:.2f}s)")


if __name__ == "__main__":
    main()
