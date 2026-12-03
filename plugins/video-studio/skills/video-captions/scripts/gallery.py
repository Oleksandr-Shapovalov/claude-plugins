#!/usr/bin/env python3
"""Галерея стилей субтитров: один и тот же момент ролика во всех пресетах (с названием и шрифтами),
чтобы пользователь выбрал глазами. Плюс запоминание выбора.

  PY scripts/gallery.py /abs/work/captions.json -o /abs/work/choose [--time T] [--presets a,b,c]
  PY scripts/gallery.py --list
  PY scripts/gallery.py --remember clean-minimal

--time по умолчанию: середина первой фразы с акцентом (чтобы было видно, как выглядит акцентное слово).
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
from vstudio import gallery  # noqa: E402

PRESETS = SKILL / "presets"


def fonts_of(preset: dict) -> str:
    fams = []
    for url in preset.get("fonts", []):
        for m in re.finditer(r"family=([^:&]+)", url):
            fams.append(m.group(1).replace("+", " "))
    if preset.get("accentGlyphs"):
        fams.append("акцент — буквы-картинки")
    return ", ".join(dict.fromkeys(fams)) or "системный"


def presets():
    out = {}
    for d in sorted(PRESETS.iterdir()):
        if (d / "preset.json").exists():
            out[d.name] = json.loads((d / "preset.json").read_text())
    return out


def pick_time(caps: dict) -> float:
    for ph in caps["phrases"]:
        for w in ph["words"]:
            if w.get("emphasis"):
                return round((w["start"] + w["end"]) / 2, 2)
    ph = caps["phrases"][min(2, len(caps["phrases"]) - 1)]["words"]
    return round((ph[0]["start"] + ph[-1]["end"]) / 2, 2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("captions", type=Path, nargs="?")
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--time", type=float)
    ap.add_argument("--presets", help="через запятую; по умолчанию все")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--remember", metavar="NAME")
    a = ap.parse_args()

    allp = presets()
    last = gallery.load_prefs().get("captions_preset")
    if a.list:
        for n, p in allp.items():
            print(f"{n:16s} [{fonts_of(p)}] {p.get('description', '')}{'  ← в прошлый раз' if n == last else ''}")
        return
    if a.remember:
        if a.remember not in allp:
            sys.exit(f"ОШИБКА: нет пресета {a.remember}. Есть: {', '.join(allp)}")
        gallery.save_pref("captions_preset", a.remember)
        print(f"запомнил стиль субтитров: {a.remember}")
        return
    if not a.captions:
        sys.exit("нужен captions.json (сначала scripts/transcribe.py)")

    caps = json.loads(a.captions.read_text())
    t = a.time if a.time is not None else pick_time(caps)
    names = a.presets.split(",") if a.presets else list(allp)
    names.sort(key=lambda n: n != last)
    out_dir = a.out or a.captions.parent / "choose"
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        for n in names:
            pd = td / n
            r = subprocess.run([sys.executable, str(SKILL / "scripts/render.py"), str(a.captions), "--preset", n,
                                "--preview", str(t), "--preview-dir", str(pd)], capture_output=True, text=True)
            pngs = sorted(pd.glob("preview_*.png"))
            if r.returncode or not pngs:
                print(f"пропускаю {n}: {r.stderr[-300:]}", file=sys.stderr)
                continue
            crop = td / f"{n}.png"   # нижние 55% кадра — там субтитры
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(pngs[0]), "-vf",
                            "crop=iw:ih*0.55:0:ih*0.45,scale=540:-2", str(crop)], check=True)
            p = allp[n]
            items.append((crop, n, f"Шрифт: {fonts_of(p)}. {p.get('description', '')}", n == last))
            print(f"  {n} готов", file=sys.stderr)
        out = gallery.make_gallery(items, out_dir / "gallery_captions.png", cols=4, cell_w=270,
                                   title=f"Стили субтитров на {t} с")
    print(f"GALLERY: {out}")
    print("Варианты:", ", ".join(f"{i}. {it[1]}" for i, it in enumerate(items, 1)))


if __name__ == "__main__":
    main()
