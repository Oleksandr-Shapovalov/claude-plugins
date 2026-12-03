#!/usr/bin/env python3
"""Уборка рабочих файлов монтажа после экспорта.

  PY cleanup.py PATH [PATH ...]          — показать, что будет удалено (ничего не удаляет)
  PY cleanup.py PATH [PATH ...] --yes    — удалить
  PY cleanup.py PATH --move-final        — заодно перенести final_*.mp4 и обложки на уровень выше (к исходнику)

PATH — рабочая папка (edit/) или любая папка выше: рабочие папки ищутся рекурсивно.
Рабочая папка = папка, где лежит final_*.mp4 (значит, экспорт сделан). Без final_*.mp4 папка не трогается.

Удаляется: промежуточные видео NN_*.mov (01_cut, 02_audio, 03_look, 04_zoom, 05_captions...), *.cuts.json,
папки с превью (preview, look_preview, choose, zoom_preview, cap_preview, cover/cand_*).
Остаётся: final_*.mp4, обложки cover*.jpg, edl.json и captions.json (килобайты; по ним можно переделать ролик
без повторного распознавания). Исходники (IMG_*.MOV и т.п.) не трогаются никогда.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

INTERMEDIATE = re.compile(r"^\d\d_.+\.(mov|mp4|wav)$", re.I)
PREVIEW_DIRS = {"preview", "look_preview", "choose", "zoom_preview", "cap_preview"}


def size(p: Path) -> int:
    return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def plan(work: Path):
    rm = []
    for f in work.iterdir():
        if f.is_file() and (INTERMEDIATE.match(f.name) or f.name.endswith(".cuts.json")):
            rm.append(f)
        elif f.is_dir() and f.name in PREVIEW_DIRS:
            rm.append(f)
        elif f.is_dir() and f.name == "cover":
            rm += [c for c in f.iterdir() if c.name.startswith("cand_") or c.name.endswith("_check.png")
                   or c.name == "cover_candidates.png"]
    return rm


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", type=Path, nargs="+")
    ap.add_argument("--yes", action="store_true", help="действительно удалить")
    ap.add_argument("--move-final", action="store_true", help="перенести final_*.mp4 и cover*.jpg к исходнику")
    a = ap.parse_args()

    works = set()
    for p in a.paths:
        p = p.expanduser().resolve()
        if not p.exists():
            sys.exit(f"ОШИБКА: нет {p}")
        for f in ([p] if p.is_file() else p.rglob("final_*.mp4")):
            if f.name.startswith("final_"):
                works.add(f.parent)
    if not works:
        print("Не нашёл рабочих папок с final_*.mp4 — нечего чистить (без экспорта ничего не удаляю).")
        return

    total = 0
    for w in sorted(works):
        rm = plan(w)
        s = sum(size(x) for x in rm)
        total += s
        keep = sorted(x.name for x in w.iterdir() if x not in rm)
        print(f"\n{w}  — освободится {s / 1e9:.2f} ГБ")
        for x in sorted(rm):
            print(f"  − {x.relative_to(w)}{'/' if x.is_dir() else ''}  ({size(x) / 1e6:.0f} МБ)")
        print(f"  оставляю: {', '.join(keep)}")
        if a.yes:
            for x in rm:
                shutil.rmtree(x) if x.is_dir() else x.unlink()
            if a.move_final:
                for f in list(w.glob("final_*.mp4")) + list((w / "cover").glob("cover*.jpg")):
                    dst = w.parent / (f"{w.parent.name}_{f.name}" if f.parent == w else f.name)
                    shutil.move(str(f), dst)
                    print(f"  → перенёс {f.name} в {dst}")
    print(f"\nИтого: {total / 1e9:.2f} ГБ в {len(works)} папк(ах).", "Удалено." if a.yes else
          "Ничего не удалено — запусти с --yes.")


if __name__ == "__main__":
    main()
