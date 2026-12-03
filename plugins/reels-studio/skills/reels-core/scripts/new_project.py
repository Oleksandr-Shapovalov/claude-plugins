#!/usr/bin/env python3
"""Создаёт папку нового ролика с project.json.

Использование:
    python3 scripts/new_project.py <папка> [--scene stage] [--theme pastel] [--cast роль=персонаж ...] [--format teacher-explainer] [--custom-scene]

    --cast          роли и персонажи из библиотеки, напр. --cast olena=teacher-olena maks=student-maks
    --format        формат (обвес): в project.json появится раздел content под него; без формата пишутся beats напрямую
    --custom-scene  скопировать сцену в проект как scene.js, чтобы переписать под тему
Создаёт project.json и voice/. Только стандартная библиотека.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import find_asset, list_assets, scene_points  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--scene", default="stage")
    ap.add_argument("--theme", default="pastel")
    ap.add_argument("--cast", nargs="*", default=["host=teacher-olena"])
    ap.add_argument("--format")
    ap.add_argument("--custom-scene", action="store_true")
    ap.add_argument("--lang", default="uk")
    a = ap.parse_args()
    d = Path(a.dir).resolve()
    if (d / "project.json").exists():
        sys.exit(f"{d}/project.json уже есть, не перезаписываю")
    src = find_asset("scene", a.scene)
    if not src:
        sys.exit(f"нет сцены {a.scene}. Есть: {', '.join(list_assets('scene'))}")
    cast = dict(x.split("=", 1) for x in a.cast)
    for r, c in cast.items():
        if not find_asset("character", c):
            sys.exit(f"нет персонажа {c}. Есть: {', '.join(list_assets('character'))}")
    (d / "voice").mkdir(parents=True, exist_ok=True)
    pts = scene_points(src) or []
    project = {"slug": d.name, "lang": a.lang, "platform": "universal", "theme": a.theme,
               "scene": "./scene.js" if a.custom_scene else a.scene, "cast": cast}
    role = next(iter(cast))
    if a.format:
        project["format"] = a.format
        project["content"] = {}
    else:
        project["overlay"] = {"topic": "", "progress": False, "subtitles": True}
        project["beats"] = [{"do": "enter", "who": role, "at": pts[0] if pts else "", "style": "pop"},
                            {"do": "say", "who": role, "text": "Перша репліка."}]
    (d / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.custom_scene:
        shutil.copy(src, d / "scene.js")
    print(f"Создано: {d}\nТочки сцены: {', '.join(pts)}")


if __name__ == "__main__":
    main()
