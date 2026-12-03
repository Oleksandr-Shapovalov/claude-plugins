#!/usr/bin/env python3
"""Тема (theme.json) из картинки: фото, логотип, скрин бренда, мудборд.

Использование:
    bash scripts/py.sh palette.py <картинка> <id_темы> [--library ~/reels-library] [--name "Название"] [--mood pastel|vivid|dark]

Что делает (детерминированно):
  1. k-means по пикселям картинки, 10 кластеров, отбрасывает почти серые и редкие;
  2. раскладывает цвета по ролям: фон (3 светлых оттенка), accent, accent2, highlight, текст, палитра карточек (6 цветов);
  3. проверяет контраст текста на белой карточке (не ниже 7:1) и при нужде затемняет;
  4. пишет <library>/themes/<id>.json и рядом <id>.png со свотчами для проверки глазами.
mood: pastel = светлый фон (по умолчанию), vivid = насыщенный фон, dark = тёмный фон и тёмные карточки.
Зависимости: numpy, pillow (bash scripts/setup.sh).
"""
import argparse
import colorsys
import json
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("Нет зависимостей. Один раз: bash scripts/setup.sh, затем: bash scripts/py.sh palette.py ...")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import BUILTIN_LIB, read_json  # noqa: E402


def hexc(rgb):
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, round(c)))) for c in rgb)


def hls(rgb):
    return colorsys.rgb_to_hls(*(c / 255 for c in rgb))


def from_hls(h, l, s):
    return tuple(c * 255 for c in colorsys.hls_to_rgb(h % 1, max(0, min(1, l)), max(0, min(1, s))))


def lum(rgb):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb)
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)


def kmeans(px, k=10, iters=25, seed=3):
    rng = np.random.default_rng(seed)
    cent = px[rng.choice(len(px), k, replace=False)]
    for _ in range(iters):
        d = ((px[:, None, :] - cent[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for j in range(k):
            m = px[lab == j]
            if len(m):
                cent[j] = m.mean(0)
    counts = np.bincount(lab, minlength=k)
    return cent, counts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("id")
    ap.add_argument("--library", default=str(Path("~/reels-library").expanduser()))
    ap.add_argument("--name")
    ap.add_argument("--mood", default="pastel", choices=["pastel", "vivid", "dark"])
    a = ap.parse_args()

    img = Image.open(a.image).convert("RGB")
    img.thumbnail((160, 160))
    px = np.asarray(img, dtype=float).reshape(-1, 3)
    cent, counts = kmeans(px)
    cols = [(tuple(c), n) for c, n in zip(cent, counts) if n > len(px) * .01]
    chroma = [(c, n) for c, n in cols if hls(c)[2] > .1 and .12 < hls(c)[1] < .9] or cols
    chroma.sort(key=lambda cn: -(hls(cn[0])[2] * (cn[1] ** .5)))

    def distinct(colors, need, min_dh=.07):
        out = []
        for c in colors:
            if all(min(abs(hls(c)[0] - hls(o)[0]), 1 - abs(hls(c)[0] - hls(o)[0])) > min_dh for o in out):
                out.append(c)
            if len(out) == need:
                break
        return out

    base = distinct([c for c, _ in chroma], 6)
    # мало цветов на картинке: добираем гармоничными тонами (комплементарный и соседние к главному)
    h0_, l0_, s0_ = hls(base[0]) if base else (.7, .6, .8)
    for dh in (.5, .08, -.08, .42, .58, .25):
        if len(base) >= 6:
            break
        cand = from_hls(h0_ + dh, l0_, max(s0_, .6))
        if all(min(abs(hls(cand)[0] - hls(o)[0]), 1 - abs(hls(cand)[0] - hls(o)[0])) > .05 for o in base):
            base.append(cand)
    while len(base) < 6:
        base.append(from_hls(h0_ + .13 * len(base), l0_, max(s0_, .6)))
    # карточки: насыщенные, средней светлоты, чтобы белый текст на чипе читался
    pal = [from_hls(hls(c)[0], min(max(hls(c)[1], .45), .58), max(hls(c)[2], .65)) for c in base]
    accent, accent2 = pal[0], pal[1]
    yellowish = sorted(base, key=lambda c: abs(((hls(c)[0] - .14 + .5) % 1) - .5))[0]
    highlight = from_hls(hls(yellowish)[0], .68, .95)
    h0 = hls(accent)[0]
    dark = a.mood == "dark"
    if a.mood == "pastel":
        bg = [from_hls(hls(accent2)[0], .92, .8), from_hls(h0, .94, .7), from_hls(hls(pal[2])[0], .9, .75)]
    elif a.mood == "vivid":
        bg = [from_hls(hls(accent2)[0], .72, .85), from_hls(h0, .66, .8), from_hls(hls(pal[2])[0], .6, .8)]
    else:
        bg = [from_hls(h0, .16, .45), from_hls(h0, .11, .4), from_hls(hls(pal[2])[0], .08, .4)]
    card_bg = (36, 34, 52) if dark else (255, 255, 255)
    text = from_hls(h0, .88, .2) if dark else from_hls(h0, .16, .35)
    while contrast(text, card_bg) < 7:
        h, l, s = hls(text)
        text = from_hls(h, l + (.03 if dark else -.03), s)
    muted = from_hls(h0, .65 if dark else .55, .15)
    pill_text = from_hls(h0, .3, .45)
    theme = {
        "name": a.name or a.id,
        "source": str(Path(a.image).name),
        "background": [hexc(c) for c in bg],
        "accent": hexc(accent), "accent2": hexc(accent2), "highlight": hexc(highlight),
        "text": hexc(text), "muted": hexc(muted),
        "card": {"bg": hexc(card_bg), "radius": 48, "shadow": "rgba(0,0,0,.45)" if dark else "rgba(40,30,70,.25)"},
        "pill": {"bg": "rgba(20,18,30,.75)" if dark else "rgba(255,255,255,.9)", "text": "#ffffff" if dark else hexc(pill_text)},
        "palette": [hexc(c) for c in pal],
        "font": {"family": "Nunito", "google": "Nunito:wght@700;800;900"},
        "light": {"sky": "#ffffff", "ground": hexc(from_hls(hls(accent2)[0], .85, .6)), "sun": "#fff4e6", "rim": hexc(from_hls(h0, .8, .6))},
        "scene": {},
    }
    out_dir = Path(a.library).expanduser() / "themes"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{a.id}.json"
    out.write_text(json.dumps(theme, ensure_ascii=False, indent=2), encoding="utf-8")
    # свотчи
    sw = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(sw)
    for i, c in enumerate(theme["background"]):
        d.rectangle([i * 300, 0, i * 300 + 300, 140], fill=c)
    for i, k in enumerate(["accent", "accent2", "highlight", "text", "muted"]):
        d.rectangle([i * 180, 140, i * 180 + 180, 280], fill=theme[k])
    for i, c in enumerate(theme["palette"]):
        d.rectangle([i * 150, 280, i * 150 + 150, 420], fill=c)
    sw.save(out.with_suffix(".png"))
    print(f"Тема: {out}\nСвотчи: {out.with_suffix('.png')} (ряд 1 фон, ряд 2 accent/accent2/highlight/text/muted, ряд 3 карточки)")


if __name__ == "__main__":
    main()
