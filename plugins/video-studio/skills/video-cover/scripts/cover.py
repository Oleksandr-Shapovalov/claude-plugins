#!/usr/bin/env python3
"""Обложка для Reels / TikTok / Shorts: лучший кадр с лицом + крупный заголовок.

  PY cover.py candidates VIDEO -o /abs/work/cover [--n 8]
        → кадры-кандидаты (лицо в фокусе, глаза открыты, кадр резкий) + сетка cover_candidates.png
  PY cover.py make VIDEO --time 12.4 --title "Чому болять *зуби мудрості*" -o /abs/work/cover \
        [--style orange-glow|clean|bold] [--pos bottom|top] [--name cover]
        → cover.jpg 1080×1920 + cover_check.png (полный кадр | как видно в сетке профиля 3:4)

В заголовке *слово* — акцент (другой шрифт/цвет). Берите кадр из видео БЕЗ субтитров (03_look.mov / 04_zoom.mov).
Заголовок ставится внутрь центральной зоны 3:4: Instagram и TikTok в сетке профиля обрезают обложку до 3:4.
"""
import argparse
import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import gallery, media  # noqa: E402

SW, SH = 360, 640   # размер для анализа


def read_frames(video: Path, every: float):
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps=1/{every},scale={SW}:{SH}",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    i = 0
    while True:
        buf = p.stdout.read(SW * SH * 3)
        if len(buf) < SW * SH * 3:
            break
        yield i * every + every / 2, np.frombuffer(buf, np.uint8).reshape(SH, SW, 3)
        i += 1
    p.wait()


def score_frames(video: Path, every: float):
    try:
        import cv2
    except ImportError:
        media.die("нет opencv: bash <плагин>/bin/setup.sh")
    face_c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    eye_c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
    smile_c = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_smile.xml")
    rows = []
    for t, img in read_frames(video, every):
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        sharp_all = cv2.Laplacian(g, cv2.CV_64F).var()
        faces = face_c.detectMultiScale(g, 1.1, 6, minSize=(60, 60))
        r = {"t": round(t, 2), "face": 0, "eyes": 0, "smile": 0, "sharp_face": 0.0, "sharp_all": sharp_all,
             "size": 0.0, "center": 0.0}
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            roi = g[y:y + h, x:x + w]
            r["face"] = 1
            r["sharp_face"] = cv2.Laplacian(roi, cv2.CV_64F).var()
            eyes = eye_c.detectMultiScale(roi[: h // 2], 1.1, 5, minSize=(w // 10, w // 10))
            r["eyes"] = min(len(eyes), 2) / 2
            r["smile"] = 1 if len(smile_c.detectMultiScale(roi[h // 2:], 1.5, 18, minSize=(w // 4, h // 10))) else 0
            rel = w / SW
            r["size"] = float(np.exp(-((rel - 0.45) / 0.18) ** 2))            # лицо ~45% ширины — идеально
            r["center"] = 1 - min(1, abs((x + w / 2) / SW - 0.5) * 2.5)
        rows.append(r)
    if not rows:
        media.die("не удалось прочитать кадры")

    def norm(k):
        v = np.array([r[k] for r in rows], float)
        lo, hi = np.percentile(v, 5), np.percentile(v, 95)
        return np.clip((v - lo) / (hi - lo + 1e-9), 0, 1)

    sf, sa = norm("sharp_face"), norm("sharp_all")
    for r, a, b in zip(rows, sf, sa):
        r["score"] = round(r["face"] * (0.30 * a + 0.15 * b + 0.25 * r["eyes"] + 0.15 * r["size"]
                                        + 0.07 * r["center"] + 0.08 * r["smile"]), 3)
    return rows


def candidates(a):
    rows = score_frames(a.video, a.every)
    rows.sort(key=lambda r: -r["score"])
    picked = []
    for r in rows:
        if r["score"] <= 0:
            break
        if all(abs(r["t"] - p["t"]) >= a.min_gap for p in picked):
            picked.append(r)
        if len(picked) >= a.n:
            break
    if not picked:
        media.die("не нашёл кадров с лицом — выбери время вручную и вызови make --time")
    out = a.out or a.video.parent / "cover"
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for i, r in enumerate(sorted(picked, key=lambda r: r["t"]), 1):
        p = out / f"cand_{i:02d}_{r['t']:.1f}s.jpg"
        media.run(["ffmpeg", "-v", "error", "-y", "-ss", str(r["t"]), "-i", a.video, "-frames:v", "1",
                   "-q:v", "2", p], "ffmpeg frame")
        note = f"{r['t']:.1f} с · оценка {r['score']:.2f}" + (" · глаза открыты" if r["eyes"] >= 1 else "") \
            + (" · улыбка" if r["smile"] else "")
        items.append((p, f"кадр {r['t']:.1f} с", note, False))
    sheet = gallery.make_gallery(items, out / "cover_candidates.png", cols=4, cell_w=240,
                                 title="Кадры для обложки")
    print(f"GALLERY: {sheet}")
    for i, it in enumerate(items, 1):
        print(f"  {i}. {it[1]} — {it[2]}")


STYLES = {
    "orange-glow": """
      .title{font-family:Montserrat;font-weight:900;text-transform:uppercase;color:#fff;font-size:118px;
             line-height:1.14;letter-spacing:-.01em;text-shadow:0 6px 30px rgba(0,0,0,.45)}
      .acc{font-family:'Playfair Display';font-style:italic;font-weight:800;text-transform:none;color:#fff;
           background:#1b120c;padding:0 .18em .06em;border-radius:.16em;box-decoration-break:clone;
           -webkit-box-decoration-break:clone;color:#ffb15c}
      .glow{background:radial-gradient(60% 45% at 50% 70%,rgba(255,122,24,.55),rgba(255,122,24,0) 70%),
            linear-gradient(to top,rgba(0,0,0,.55),rgba(0,0,0,0) 55%)}""",
    "clean": """
      .title{font-family:Inter;font-weight:800;text-transform:lowercase;color:#fff;font-size:112px;
             line-height:1.0;letter-spacing:-.05em;text-shadow:0 2px 10px rgba(0,0,0,.28)}
      .acc{color:#fff;font-style:italic}
      .glow{background:linear-gradient(to top,rgba(0,0,0,.35),rgba(0,0,0,0) 45%)}""",
    "bold": """
      .title{font-family:Rubik;font-weight:900;text-transform:uppercase;color:#fff;font-size:128px;
             line-height:.98;-webkit-text-stroke:10px #000;paint-order:stroke fill;
             text-shadow:0 10px 0 rgba(0,0,0,.35)}
      .acc{color:#ffe14d}
      .glow{background:linear-gradient(to top,rgba(0,0,0,.4),rgba(0,0,0,0) 50%)}""",
}
FONTS = ("https://fonts.googleapis.com/css2?family=Montserrat:wght@900&family=Playfair+Display:ital,wght@1,800"
         "&family=Inter:wght@800&family=Rubik:wght@900&display=block")


def make(a):
    info = media.probe(a.video)
    out = a.out or a.video.parent / "cover"
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or "cover"
    with tempfile.TemporaryDirectory() as td:
        bg = Path(td) / "bg.png"
        media.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.time), "-i", a.video, "-frames:v", "1",
                   "-vf", "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                   bg], "ffmpeg frame")
        title = html.escape(a.title)
        title = re.sub(r"\*(.+?)\*", r'<span class="acc">\1</span>', title)
        # Зона 3:4 в кадре 1080×1920: y 240…1680. Заголовок — внутри неё, не на лице.
        pos = "bottom:330px" if a.pos == "bottom" else "top:300px"
        page = f"""<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{FONTS}"><style>
          html,body{{margin:0;width:1080px;height:1920px;overflow:hidden}}
          .bg{{position:absolute;inset:0;background:url('{bg.as_uri()}') center/cover}}
          .glow{{position:absolute;inset:0}}
          .wrap{{position:absolute;left:80px;right:80px;{pos};text-align:center}}
          {STYLES[a.style]}
        </style><div class="bg"></div><div class="glow"></div><div class="wrap"><div class="title">{title}</div></div>"""
        hp = Path(td) / "c.html"
        hp.write_text(page)
        png = Path(td) / "c.png"
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            try:
                b = pw.chromium.launch(channel="chrome", headless=True)
            except Exception:
                b = pw.chromium.launch(headless=True)
            pg = b.new_page(viewport={"width": 1080, "height": 1920})
            pg.goto(hp.as_uri())
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(300)
            # Длинный заголовок — уменьшаем кегль, пока не влезет в 3 строки
            pg.evaluate("""() => { const t=document.querySelector('.title'); let fs=parseFloat(getComputedStyle(t).fontSize);
                const lh=()=>parseFloat(getComputedStyle(t).lineHeight)||fs;
                while (t.getBoundingClientRect().height > lh()*3.2 && fs>60){ fs-=4; t.style.fontSize=fs+'px'; } }""")
            pg.screenshot(path=str(png))
            b.close()
        cover = out / f"{name}.jpg"
        media.run(["ffmpeg", "-v", "error", "-y", "-i", png, "-q:v", "1", cover], "ffmpeg jpg")
        check = out / f"{name}_check.png"
        media.run(["ffmpeg", "-v", "error", "-y", "-i", png, "-filter_complex",
                   "[0:v]split[a][b];[a]scale=540:960[f];[b]crop=1080:1440:0:240,scale=720:960[g];"
                   "[f]pad=560:960:0:0:color=#141414[f2];[f2][g]hstack", check], "ffmpeg check")
    print(f"OK: {cover}")
    print(f"CHECK: {check}  (слева вся обложка, справа — как она выглядит в сетке профиля 3:4)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidates")
    c.add_argument("video", type=Path)
    c.add_argument("-o", "--out", type=Path)
    c.add_argument("--n", type=int, default=8)
    c.add_argument("--every", type=float, default=0.4, help="шаг анализа, с")
    c.add_argument("--min-gap", type=float, default=1.5, help="кандидаты не ближе друг к другу, с")
    m = sub.add_parser("make")
    m.add_argument("video", type=Path)
    m.add_argument("--time", type=float, required=True)
    m.add_argument("--title", required=True, help="заголовок; *слово* — акцент")
    m.add_argument("--style", choices=list(STYLES), default="orange-glow")
    m.add_argument("--pos", choices=["bottom", "top"], default="bottom")
    m.add_argument("--name", help="имя файла без расширения (по умолчанию cover)")
    m.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    {"candidates": candidates, "make": make}[a.cmd](a)


if __name__ == "__main__":
    main()
