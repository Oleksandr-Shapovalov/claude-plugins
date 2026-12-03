#!/usr/bin/env python3
"""Финальный файл для загрузки в Reels / TikTok / Shorts.

  PY export.py IN.mov -o final_reels.mp4 [--platform universal|reels|tiktok|shorts] [--fps 30]
  PY export.py IN.mov --check          — только проверить исходник и сказать, что не так

Что делает: 1080×1920 (Lanczos), постоянный fps, H.264 High с высоким битрейтом и aq-mode=3
(меньше «ступенек» на градиентах и в тенях), явная разметка Rec.709 SDR, AAC 320k 48 кГц, faststart.
Соцсеть всё равно пережмёт — задача отдать ей максимально чистый исходник ровно в её формате,
чтобы пережатие было одно, а не два (масштаб + сжатие).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import media  # noqa: E402

PLATFORMS = {
    # max_mb — с запасом под лимиты приложений; crf/maxrate — под визуально-без-потерь исходник
    "universal": {"crf": 14, "maxrate": "40M", "max_mb": 280},
    "reels": {"crf": 14, "maxrate": "50M", "max_mb": 1000},
    "tiktok": {"crf": 15, "maxrate": "35M", "max_mb": 280},
    "shorts": {"crf": 13, "maxrate": "60M", "max_mb": 2000},
}
CHECKLIST = {
    "reels": "Instagram: Настройки → Использование данных и качество медиа → «Загружать в высшем качестве» ВКЛ. "
             "Грузи по Wi-Fi, из приложения Instagram/Edits, не через сторонние планировщики.",
    "tiktok": "TikTok: при публикации → Ещё параметры → «Загружать в HD» ВКЛ. Грузи по Wi-Fi.",
    "shorts": "YouTube: грузи из приложения YouTube по Wi-Fi; первые часы ролик может быть в низком качестве — "
              "HD-версия догружается позже.",
}


def check(info, fps, strict=False):
    notes = []
    if info["hdr"]:
        notes.append("исходник HDR → в соцсетях выцветет/пересветится. Снимай в SDR (на iPhone выключи HDR-видео)")
    if info["h"] < 1920 or info["w"] < 1080:
        notes.append(f"исходник {info['w']}×{info['h']} меньше 1080×1920 — будет апскейл, картинка мягче")
    if abs(info["w"] / info["h"] - 9 / 16) > 0.01:
        notes.append(f"пропорция {info['w']}×{info['h']} не 9:16 — будет обрезка по центру")
    if info["h"] <= 1920 and info["vcodec"] in ("hevc", "h264") and info["bit_rate"] and info["bit_rate"] < 8e6:
        notes.append(f"низкий битрейт исходника {info['bit_rate'] / 1e6:.1f} Мбит/с — мелкие детали уже потеряны")
    if info["fps"] > 60:
        notes.append(f"{info['fps']:g} fps → будет {fps}")
    if strict and info["h"] <= 1920:
        notes.append("совет: снимай в 4K — после уменьшения до 1080×1920 картинка заметно резче")
    return notes


def gop_fps(fps: str) -> int:
    n, _, d = str(fps).partition("/")
    return max(1, round(float(n) / float(d or 1)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--platform", choices=list(PLATFORMS), default="universal")
    ap.add_argument("--fps", default=None, help="по умолчанию как в исходнике (24/25/30/60)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--crf", type=int, help="переопределить качество (меньше = лучше; 12 — почти без потерь)")
    ap.add_argument("--maxrate", help="переопределить потолок битрейта, например 60M")
    a = ap.parse_args()

    info = media.probe(a.input)
    fps = a.fps or (info["fps_str"] if info["fps"] <= 60 else "30")
    notes = check(info, fps, strict=a.check)
    for n in notes:
        print(f"• {n}")
    if a.check:
        return
    pr = dict(PLATFORMS[a.platform])
    if a.crf is not None:
        pr["crf"] = a.crf
    if a.maxrate:
        pr["maxrate"] = a.maxrate
    out = a.out or a.input.with_name(f"{a.input.stem}_{a.platform}.mp4")

    vf = ("scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos+accurate_rnd+full_chroma_int,"
          f"crop=1080:1920,setsar=1,fps={fps},format=yuv420p")
    maxrate = int(pr["maxrate"].rstrip("M"))
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", a.input, "-map", "0:v:0", "-map", "0:a:0?", "-vf", vf,
           "-c:v", "libx264", "-preset", "slow", "-profile:v", "high", "-level:v", "4.2",
           "-crf", str(pr["crf"]), "-maxrate", pr["maxrate"], "-bufsize", f"{maxrate * 2}M",
           "-x264-params", "aq-mode=3:aq-strength=0.9:deblock=-1,-1",
           "-g", str(2 * gop_fps(fps)), "-bf", "2",
           *media.color_args(info),
           "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
           "-movflags", "+faststart", out]
    print(f"экспорт {a.platform}: 1080×1920 @ {fps} fps, crf {pr['crf']}, до {pr['maxrate']}bit/s ...", file=sys.stderr)
    media.run(cmd, "ffmpeg export")
    mb = out.stat().st_size / 1e6
    o = media.probe(out)
    print(f"OK: {out}  ({o['w']}×{o['h']}, {o['dur']:.1f}s, {mb:.0f} МБ, {o['bit_rate'] / 1e6:.1f} Мбит/с)")
    if mb > pr["max_mb"]:
        print(f"ВНИМАНИЕ: {mb:.0f} МБ больше лимита {pr['max_mb']} МБ для {a.platform}")
    for p, text in CHECKLIST.items():
        if a.platform in (p, "universal"):
            print(f"  → {text}")


if __name__ == "__main__":
    main()
