#!/usr/bin/env python3
"""Быстрое превью персонажа, темы или сцены: собирает демо-ролик на ~15 c без озвучки.

Использование:
    python3 scripts/preview.py character <id> [--theme pastel] [--out папка]
    python3 scripts/preview.py theme <id> [--character teacher-olena] [--out папка]
    python3 scripts/preview.py scene <id> [--character teacher-olena] [--theme pastel] [--out папка]

По умолчанию пишет в ./preview-<kind>-<id>/index.html. Открой в браузере; ?safe покажет безопасные зоны.
Только стандартная библиотека.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import find_asset, scene_points, read_json  # noqa: E402
from build import build  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["character", "theme", "scene"])
    ap.add_argument("id")
    ap.add_argument("--theme", default="pastel")
    ap.add_argument("--character", default="teacher-olena")
    ap.add_argument("--out")
    a = ap.parse_args()
    char = a.id if a.kind == "character" else a.character
    theme = a.id if a.kind == "theme" else a.theme
    scene = a.id if a.kind == "scene" else "stage"
    out = Path(a.out or f"preview-{a.kind}-{a.id}").resolve()
    out.mkdir(parents=True, exist_ok=True)
    cpath = find_asset("character", char)
    if not cpath:
        sys.exit(f"персонаж {char} не найден")
    spath = find_asset("scene", scene)
    pts = scene_points(spath) if spath else None
    if not pts:
        sys.exit(f"сцена {scene} не найдена или без SCENE_INFO.points")
    name = read_json(cpath).get("name", char)
    p0, p1, p2 = pts[0], pts[min(1, len(pts) - 1)], pts[min(3, len(pts) - 1)]
    beats = [
        {"do": "title", "kicker": "PREVIEW", "line1": name if a.kind == "character" else a.id, "line2": a.kind, "dur": 2.2},
        {"do": "enter", "who": "c", "at": p1, "style": "drop", "hello": "Привіт!", "parallel": True},
        {"do": "say", "who": "c", "text": "Привіт! Я тут для перевірки, як я виглядаю.", "gesture": "wave", "shot": "close"},
        {"do": "walk", "who": "c", "to": p0},
        {"do": "say", "who": "c", "text": "Ось так я ходжу і розповідаю.", "shot": "close", "card": {"index": 1, "total": 2, "title": "Картка", "text": "Так виглядає картка з темою."}},
        {"do": "jump", "who": "c", "to": p2, "trick": "flip"},
        {"do": "say", "who": "c", "text": "А так я стрибаю з сальто!", "gesture": "point:" + p0, "card": {"index": 2, "total": 2, "title": "Стрибок", "text": "Камера відʼїжджає і наїжджає."}},
        {"do": "outro", "title": "Кінець превʼю", "sub": a.kind + ": " + a.id},
        {"do": "say", "who": "c", "text": "Бувай!", "gesture": "wave", "shot": "outro", "delay": .3},
    ]
    project = {"slug": f"preview-{a.id}", "lang": "uk", "platform": "universal", "theme": theme, "scene": scene,
               "cast": {"c": char}, "overlay": {"topic": "PREVIEW", "progress": True}, "beats": beats}
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    html = build(out)
    print(f"Превью: {html}")


if __name__ == "__main__":
    main()
