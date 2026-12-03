#!/usr/bin/env python3
"""captions.json + пресет -> видео с анимированными субтитрами (или PNG-превью).

Запуск (из корня скилла):
  ~/.local/share/video-studio/venv/bin/python scripts/render.py CAPTIONS.json --preset orange-glow -o out.mp4
  ~/.local/share/video-studio/venv/bin/python scripts/render.py CAPTIONS.json --preset dark-fade --preview 2.5,7,12 --preview-dir prev/
Опции:
  --preset NAME|PATH   папка в presets/ или путь к своей папке с preset.json + preset.css
  --video PATH         исходник (по умолчанию поле "video" из captions.json)
  --platform           universal (по умолчанию) | tiktok | reels | shorts — какие безопасные зоны брать
  --range A-B          отрендерить только кусок (секунды), удобно для проверки
  --workers N          параллельных браузеров (по умолчанию 4)
  --crf N              качество x264 (по умолчанию 18)

Как работает: headless Chrome открывает assets/renderer.html, пресет и субтитры передаются в window.__init,
для каждого кадра вызывается window.__seek(t) и снимается PNG нижней части кадра с прозрачным фоном.
Одинаковые кадры не перерисовываются (hardlink). Потом ffmpeg накладывает слой на исходник, звук сохраняется.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
RENDERER = SKILL / "assets" / "renderer.html"


def die(msg):
    sys.exit(f"ОШИБКА: {msg}")


def probe(video: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_format",
                        "-of", "json", str(video)], capture_output=True, text=True)
    if r.returncode != 0:
        die(f"ffprobe не открыл {video}: {r.stderr[-400:]}")
    j = json.loads(r.stdout)
    s = j["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    rot = 0
    for sd in s.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    rot = int(s.get("tags", {}).get("rotate", rot))
    if abs(rot) % 180 == 90:
        w, h = h, w
    num, den = s.get("avg_frame_rate", "30/1").split("/")
    fps = float(num) / float(den) if float(den) else 30.0
    if not 10 <= fps <= 120:
        num, den = s.get("r_frame_rate", "30/1").split("/")
        fps = float(num) / float(den)
    dur = float(s.get("duration") or j["format"]["duration"])
    return {"w": w, "h": h, "fps": fps, "fps_str": s.get("avg_frame_rate", "30/1"), "dur": dur}


def load_preset(arg: str) -> tuple[dict, str, Path]:
    p = Path(arg)
    d = p if (p / "preset.json").exists() else SKILL / "presets" / arg
    if not (d / "preset.json").exists():
        names = ", ".join(sorted(x.name for x in (SKILL / "presets").iterdir() if x.is_dir()))
        die(f"Пресет '{arg}' не найден. Есть: {names}")
    css = (d / "preset.css").read_text() if (d / "preset.css").exists() else ""
    return json.loads((d / "preset.json").read_text()), css, d


def open_page(pw, cfg):
    try:
        browser = pw.chromium.launch(channel="chrome", headless=True)
    except Exception:
        browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": cfg["width"], "height": cfg["height"]}, device_scale_factor=1)
    page.goto(RENDERER.as_uri())
    info = page.evaluate("cfg => window.__init(cfg)", cfg)
    return browser, page, info


def worker(args):
    cfg, frames, fps, outdir = args
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, page, info = open_page(pw, cfg)
        clip = info["clip"]
        prev_key, prev_file = None, None
        for i in frames:
            f = os.path.join(outdir, f"{i:06d}.png")
            key = page.evaluate("t => window.__seek(t)", i / fps)
            if key == prev_key and prev_file:
                os.link(prev_file, f)
                continue
            page.screenshot(path=f, clip=clip, omit_background=True, type="png")
            prev_key, prev_file = key, f
        browser.close()
    return len(frames)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captions", type=Path)
    ap.add_argument("--preset", default="orange-glow")
    ap.add_argument("--video", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--platform", default="universal", choices=["universal", "tiktok", "reels", "shorts"])
    ap.add_argument("--preview", help="времена через запятую: делает PNG-кадры вместо видео")
    ap.add_argument("--preview-dir", type=Path)
    ap.add_argument("--range", help="A-B секунд")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()

    if not shutil.which("ffmpeg"):
        die("нет ffmpeg в PATH")
    try:
        import playwright  # noqa: F401
    except ImportError:
        die("нет playwright. Запусти ../../bin/setup.sh и вызывай через ~/.local/share/video-studio/venv/bin/python")

    caps = json.loads(a.captions.read_text())
    video = a.video or Path(caps.get("video", ""))
    if not video.exists():
        die(f"исходное видео не найдено: {video} (передай --video)")
    preset, css, pdir = load_preset(a.preset)
    v = probe(video)
    cfg = {"captions": caps, "preset": preset, "css": css, "width": v["w"], "height": v["h"], "platform": a.platform}
    # Алфавит-спрайт для акцентных слов: preset.json -> "accentGlyphs": "glyphs" (папка с manifest.json)
    if preset.get("accentGlyphs"):
        gdir = pdir / preset["accentGlyphs"]
        man = gdir / "manifest.json"
        if not man.exists():
            die(f"в пресете указан accentGlyphs, но нет {man} (сгенерируй scripts/make_glyphs.py)")
        m = json.loads(man.read_text())
        cfg["glyphs"] = {"base": gdir.resolve().as_uri() + "/", "map": m["glyphs"], "baseline": m["baseline"]}

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, page, info = open_page(pw, cfg)
        bad = [f for f, ok in info["fonts"].items() if not ok]
        if bad:
            print(f"ВНИМАНИЕ: шрифты не загрузились (нет сети?), будет fallback: {bad}", file=sys.stderr)
        small = [i for i, f in enumerate(info["fits"]) if f < 0.8]
        if small:
            print(f"ВНИМАНИЕ: фразы {small} ужаты сильнее 0.8 — лучше разбить их на две", file=sys.stderr)
        clip = info["clip"]

        if a.preview:
            outdir = a.preview_dir or a.captions.parent / "preview"
            outdir.mkdir(parents=True, exist_ok=True)
            shots = []
            for t in [float(x) for x in a.preview.split(",")]:
                page.evaluate("t => window.__seek(t)", t)
                ov = outdir / f"_overlay_{t:.2f}.png"
                page.screenshot(path=str(ov), clip=clip, omit_background=True, type="png")
                dst = outdir / f"preview_{pdir.name}_{t:06.2f}.png"
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(video), "-i", str(ov),
                                    "-filter_complex", f"[0:v][1:v]overlay=0:{clip['y']}", "-frames:v", "1", str(dst)],
                                   capture_output=True, text=True)
                ov.unlink(missing_ok=True)
                if r.returncode:
                    die(f"ffmpeg превью: {r.stderr[-400:]}")
                print(dst)
                shots.append(dst)
            browser.close()
            # Контакт-лист: нижние части всех кадров в одну картинку — агенту дешевле смотреть одну, чем N полных
            if len(shots) > 1:
                crop_top = max(0, clip["y"] - int(v["h"] * 0.05))
                n = len(shots)
                chains = "".join(f"[{i}:v]crop=iw:ih-{crop_top}:0:{crop_top},scale=360:-2[s{i}];" for i in range(n))
                sheet = outdir / f"sheet_{pdir.name}.png"
                cmd = ["ffmpeg", "-v", "error", "-y"]
                for s in shots:
                    cmd += ["-i", str(s)]
                cmd += ["-filter_complex", chains + "".join(f"[s{i}]" for i in range(n)) + f"hstack={n}", str(sheet)]
                if subprocess.run(cmd, capture_output=True).returncode == 0:
                    print(f"SHEET: {sheet}")
            return
        browser.close()

    fps = v["fps"]
    t0, t1 = 0.0, v["dur"]
    if a.range:
        t0, t1 = (float(x) for x in a.range.split("-"))
        t1 = min(t1, v["dur"])
    first, last = int(math.floor(t0 * fps)), int(math.ceil(t1 * fps))
    frames = list(range(first, last))
    out = a.out or video.with_name(video.stem + f".{pdir.name}.mp4")

    tmp = Path(tempfile.mkdtemp(prefix="captions_"))
    try:
        n = max(1, min(a.workers, os.cpu_count() or 4))
        chunk = math.ceil(len(frames) / n)
        jobs = [(cfg, frames[k:k + chunk], fps, str(tmp)) for k in range(0, len(frames), chunk)]
        st = time.time()
        print(f"рендер {len(frames)} кадров {v['w']}x{v['h']}@{fps:g}, слой {clip['height']}px, {len(jobs)} воркеров...",
              file=sys.stderr)
        with ProcessPoolExecutor(len(jobs), mp_context=get_context("spawn")) as ex:
            list(ex.map(worker, jobs))
        print(f"кадры готовы за {time.time() - st:.0f}s, собираю видео...", file=sys.stderr)

        cmd = ["ffmpeg", "-v", "error", "-y"]
        if a.range:
            cmd += ["-ss", f"{first / fps:.3f}", "-t", f"{(last - first) / fps:.3f}"]
        cmd += ["-i", str(video), "-framerate", v["fps_str"], "-start_number", str(first), "-i", str(tmp / "%06d.png"),
                "-filter_complex",
                f"[0:v]setpts=PTS-STARTPTS[b];[1:v]setpts=PTS-STARTPTS[o];"
                f"[b][o]overlay=0:{clip['y']}:eof_action=pass:format=auto,format=yuv420p[v]",
                "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf),
                *(["-c:a", "copy"] if out.suffix.lower() == ".mov" else ["-c:a", "aac", "-b:a", "320k"]),
                "-movflags", "+faststart", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            die(f"ffmpeg сборка упала:\n{r.stderr[-800:]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"OK: {out}  ({time.time() - st:.0f}s)")


if __name__ == "__main__":
    main()
