#!/usr/bin/env python3
"""Картинка: цвет (look / LUT / ручные правки), шумоподавление, резкость. Звук копируется.

  PY look.py IN.mov --compare 3,12,25 [--look natural ...]   — кадры ДО|ПОСЛЕ в одной картинке, без рендера
  PY look.py IN.mov -o 03_look.mov --look natural --denoise light --sharpen 0.3

Почему это даёт «дорого»: шум сжатие соцсетей превращает в кашу — его надо убрать ДО загрузки;
лёгкая S-кривая и аккуратная насыщенность убирают «серость» телефона; один и тот же look на всех роликах
делает ленту цельной.
"""
import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import media  # noqa: E402

LOOKS = {
    "none": [],
    # Мягкая S-кривая + чуть насыщенности: убирает «телефонную серость», кожа остаётся естественной
    "natural": ["curves=all='0/0 0.25/0.235 0.5/0.5 0.75/0.77 1/1'", "eq=saturation=1.06"],
    # natural + тёплые полутона: уютно, «дорогой» блог
    "warm": ["curves=all='0/0 0.25/0.235 0.5/0.5 0.75/0.77 1/1'", "eq=saturation=1.05",
             "colorbalance=rm=0.025:gm=0.005:bm=-0.03:rh=0.015:bh=-0.015"],
    # Светлее и чище: для тёмной комнаты / недодержки
    "bright": ["eq=gamma=1.08:contrast=1.03:saturation=1.05",
               "curves=all='0/0.01 0.5/0.52 1/1'"],
    # Кино: приглушённые цвета, тени в холод, света в тепло. Для атмосферных роликов, не для кожи крупно
    "film": ["curves=all='0/0.03 0.25/0.22 0.75/0.78 1/0.97'", "eq=saturation=0.92",
             "colorbalance=rs=-0.03:bs=0.04:rh=0.03:bh=-0.03"],
}
DENOISE = {"off": None, "light": "hqdn3d=1.5:1.2:4:4", "medium": "hqdn3d=3:2.5:6:6",
           "strong": "nlmeans=s=3:p=7:r=11"}


def chain(a):
    f = []
    if DENOISE[a.denoise]:
        f.append(DENOISE[a.denoise])           # шум убираем ДО цвета: кривые его усиливают
    if a.temp:
        f.append(f"colortemperature=temperature={a.temp}:mix=0.6")
    if any(x is not None for x in (a.brightness, a.contrast, a.saturation, a.gamma)):
        f.append("eq=" + ":".join(f"{k}={v}" for k, v in (("brightness", a.brightness), ("contrast", a.contrast),
                                                            ("saturation", a.saturation), ("gamma", a.gamma))
                                   if v is not None))
    if a.lut:
        f.append(f"lut3d=file='{Path(a.lut).resolve()}':interp=tetrahedral")
    f += LOOKS[a.look]
    if a.sharpen > 0:
        f.append(f"unsharp=5:5:{a.sharpen:.2f}:5:5:0")   # только яркость, без цветных ореолов
    return ",".join(f) or "null"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--look", choices=list(LOOKS), default="natural")
    ap.add_argument("--lut", type=Path, help=".cube файл (применяется до look; для чистого LUT ставь --look none)")
    ap.add_argument("--denoise", choices=list(DENOISE), default="light")
    ap.add_argument("--sharpen", type=float, default=0.3, help="0 — выкл, 0.3 — мягко, 0.6 — заметно")
    ap.add_argument("--temp", type=int, help="баланс белого, K: 5000 теплее, 7500 холоднее (6500 — нейтрально)")
    ap.add_argument("--brightness", type=float)
    ap.add_argument("--contrast", type=float)
    ap.add_argument("--saturation", type=float)
    ap.add_argument("--gamma", type=float)
    ap.add_argument("--compare", help="времена через запятую: сделать картинку ДО|ПОСЛЕ вместо рендера")
    ap.add_argument("--crf", type=int, default=12)
    a = ap.parse_args()

    info = media.probe(a.input)
    if info["hdr"]:
        print("ВНИМАНИЕ: исходник HDR (HLG/PQ). Цвета будут выцветшими — снимай в SDR "
              "(iPhone: Настройки → Камера → Запись видео → HDR-видео выкл).", file=sys.stderr)
    vf = chain(a)
    print(f"фильтры: {vf}", file=sys.stderr)

    if a.compare:
        out_dir = (a.out or a.input.parent / "look_preview")
        out_dir.mkdir(parents=True, exist_ok=True)
        pairs = []
        with tempfile.TemporaryDirectory() as td:
            for t in [float(x) for x in a.compare.split(",")]:
                p = Path(td) / f"{t:.2f}.png"
                media.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", a.input, "-frames:v", "1",
                           "-filter_complex",
                           f"[0:v]split[a][b];[b]{vf}[b2];[a][b2]hstack,"
                           f"drawbox=x=iw/2-1:y=0:w=2:h=ih:color=white@0.8:t=fill", str(p)], "ffmpeg compare")
                pairs.append(p)
            name = f"compare_{a.look}{'_lut' if a.lut else ''}.png"
            sheet = media.frames_sheet(pairs, out_dir / name, width=720)
        print(f"SHEET: {sheet}  (в каждой паре слева ДО, справа ПОСЛЕ)")
        return

    out = a.out or a.input.with_name(a.input.stem + "_look.mov")
    acodec = ["-c:a", "copy"] if out.suffix.lower() == ".mov" else ["-c:a", "aac", "-b:a", "320k"]
    media.run(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-vf", vf + ",format=yuv420p",
               "-map", "0:v", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
               *media.color_args(info), *acodec, out], "ffmpeg look")
    print(f"OK: {out}")


if __name__ == "__main__":
    main()
