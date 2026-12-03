#!/usr/bin/env python3
"""Картинка: цветокор пресетами в стиле CapCut (ползунки −50…50), LUT, шумоподавление, резкость, чёткость.
Звук копируется.

  PY look.py IN.mov --compare 3,12,25 --preset home          — кадры ДО|ПОСЛЕ одной картинкой, без рендера
  PY look.py IN.mov -o 03_look.mov --preset home --denoise light
  PY look.py IN.mov --preset home --set contrast=8 --set orange.saturation=-10 --compare 5
  PY look.py IN.mov --gallery 12 -o /abs/work/choose            — один кадр во ВСЕХ пресетах, сетка с подписями
  PY look.py --list                                          — список пресетов
  PY look.py --remember home                                 — запомнить выбор пользователя

Пресет = json с ползунками CapCut (см. presets/*.json и lib/vstudio/grade.py).
--set меняет любой ползунок поверх пресета; --save-preset NAME сохраняет получившееся как новый пресет.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from vstudio import gallery, grade, media  # noqa: E402

PRESETS = Path(__file__).resolve().parents[1] / "presets"
DENOISE = {"off": None, "light": "hqdn3d=1.5:1.2:4:4", "medium": "hqdn3d=3:2.5:6:6",
           "strong": "nlmeans=s=3:p=7:r=11"}


def build_chain(a, preset, tmpdir: Path) -> str:
    f = []
    if DENOISE[a.denoise]:
        f.append(DENOISE[a.denoise])            # шум убираем ДО цвета: кривые и резкость его усиливают
    if a.lut:
        f.append(f"lut3d=file='{Path(a.lut).resolve()}':interp=tetrahedral")
    if not grade.is_color_neutral(preset):
        cube = grade.write_cube(preset, tmpdir / "preset.cube")
        f.append(f"lut3d=file='{cube}':interp=tetrahedral")
    f += grade.detail_filters(preset)
    return ",".join(f) or "null"


def make_gallery(a, last):
    """Один кадр пользователя во всех пресетах (+ оригинал первым), сетка с подписями."""
    if not a.input:
        media.die("нужно видео: look.py IN.mov --gallery 12")
    out_dir = a.out or a.input.parent / "look_preview"
    out_dir.mkdir(parents=True, exist_ok=True)
    names = sorted((p.stem for p in PRESETS.glob("*.json") if p.stem != "none"),
                   key=lambda n: (n != last, n))
    items = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        src = td / "orig.png"
        media.run(["ffmpeg", "-v", "error", "-y", "-ss", a.gallery, "-i", a.input, "-frames:v", "1",
                   "-vf", "scale=600:-2", src], "ffmpeg frame")
        items.append((src, "оригинал", "без цветокора", False))
        for n in names:
            pr = grade.load_preset(n, PRESETS)
            sub = td / n
            sub.mkdir()
            vf = build_chain(argparse.Namespace(denoise=a.denoise, lut=a.lut), pr, sub)
            png = td / f"{n}.png"
            media.run(["ffmpeg", "-v", "error", "-y", "-ss", a.gallery, "-i", a.input, "-frames:v", "1",
                       "-vf", f"{vf},scale=600:-2", png], f"ffmpeg {n}")
            items.append((png, n, pr.get("description", ""), n == last))
        out = gallery.make_gallery(items, out_dir / "gallery_look.png", cols=4, cell_w=260,
                                   title=f"Пресеты цвета на кадре {a.gallery} с")
    print(f"GALLERY: {out}")
    print("Варианты:", ", ".join(f"{i}. {it[1]}" for i, it in enumerate(items, 1)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", type=Path, nargs="?")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--preset", default="home", help="имя из presets/ или путь к .json (по умолчанию home)")
    ap.add_argument("--look", dest="preset", help=argparse.SUPPRESS)   # старое имя флага
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="ползунок поверх пресета: contrast=8, sharpness=20, orange.saturation=-10")
    ap.add_argument("--lut", type=Path, help=".cube файл; применяется ДО пресета")
    ap.add_argument("--denoise", choices=list(DENOISE), default="light")
    ap.add_argument("--compare", help="времена через запятую: картинка ДО|ПОСЛЕ вместо рендера")
    ap.add_argument("--save-preset", metavar="NAME", help="сохранить пресет с учётом --set в presets/NAME.json")
    ap.add_argument("--export-cube", type=Path, help="сохранить цвет пресета как .cube (для CapCut/Resolve)")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--gallery", metavar="T", help="время кадра: картинка со всеми пресетами для выбора")
    ap.add_argument("--remember", metavar="NAME", help="запомнить пресет как выбор пользователя по умолчанию")
    ap.add_argument("--crf", type=int, default=12)
    a = ap.parse_args()

    last = gallery.load_prefs().get("look_preset")
    if a.list:
        for p in sorted(PRESETS.glob("*.json")):
            d = json.loads(p.read_text())
            print(f"{p.stem:10s} {d.get('description', '')}{'  ← в прошлый раз' if p.stem == last else ''}")
        return
    if a.remember:
        grade.load_preset(a.remember, PRESETS)
        gallery.save_pref("look_preset", a.remember)
        print(f"запомнил пресет цвета: {a.remember}")
        return
    if a.gallery:
        return make_gallery(a, last)

    preset = grade.apply_overrides(grade.load_preset(a.preset, PRESETS), a.set)
    print(f"пресет {preset.get('name', a.preset)}: {grade.describe(preset) or 'без изменений'}", file=sys.stderr)

    if a.save_preset:
        out = PRESETS / f"{a.save_preset}.json"
        out.write_text(json.dumps({**preset, "name": a.save_preset}, ensure_ascii=False, indent=2) + "\n")
        print(f"сохранён пресет: {out}")
    if a.export_cube:
        print(f"LUT: {grade.write_cube(preset, a.export_cube)}")
    if not a.input:
        return

    info = media.probe(a.input)
    if info["hdr"]:
        print("ВНИМАНИЕ: исходник HDR (HLG/PQ). Цвета будут выцветшими — снимай в SDR "
              "(iPhone: Настройки → Камера → Запись видео → HDR-видео выкл).", file=sys.stderr)

    with tempfile.TemporaryDirectory() as td:
        vf = build_chain(a, preset, Path(td))
        print(f"фильтры: {vf}", file=sys.stderr)
        if a.compare:
            out_dir = a.out or a.input.parent / "look_preview"
            out_dir.mkdir(parents=True, exist_ok=True)
            pairs = []
            for t in [float(x) for x in a.compare.split(",")]:
                p = Path(td) / f"{t:.2f}.png"
                media.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", a.input, "-frames:v", "1",
                           "-filter_complex",
                           f"[0:v]split[a][b];[b]{vf}[b2];[a][b2]hstack,"
                           f"drawbox=x=iw/2-1:y=0:w=2:h=ih:color=white@0.8:t=fill", str(p)], "ffmpeg compare")
                pairs.append(p)
            tag = a.save_preset or Path(a.preset).stem
            sheet = media.frames_sheet(pairs, out_dir / f"compare_{tag}{'_set' if a.set else ''}.png", width=720)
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
