#!/usr/bin/env python3
"""Создаёт папку нового ролика.

Использование:
    python3 scripts/new_project.py <папка> [--scene cell] [--custom-scene] [--example]

    --scene NAME     готовая сцена из assets/engine/scenes (по умолчанию cell)
    --custom-scene   скопировать сцену в проект как scene.js, чтобы агент её переписал под новую тему
    --example        взять полный пример сценария про клетку (иначе пустой шаблон)

Создаёт: scenario.json, voice/ (сюда кладётся запись). Только стандартная библиотека.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = {
    "slug": "video", "lang": "uk", "platform": "universal", "scene": "cell",
    "topic": "ТЕМА", "accent": "#7c5cff",
    "title": {"kicker": "ПРЕДМЕТ ПРОСТО", "line1": "Перший рядок", "line2": "питання?"},
    "character": {"type": "teacher"},
    "timing": {},
    "intro": {"voice": "", "hello": "Привіт!"},
    "stops": [{"key": "", "title": "", "color": "#ff4f86", "text": "", "voice": ""}],
    "outro": {"stand": "", "trick": "flip", "title": ["Фінальна думка"], "sub": "", "voice": ""},
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--scene", default="cell")
    ap.add_argument("--custom-scene", action="store_true")
    ap.add_argument("--example", action="store_true")
    a = ap.parse_args()
    d = Path(a.dir).resolve()
    if (d / "scenario.json").exists():
        sys.exit(f"{d}/scenario.json уже есть, не перезаписываю")
    src = SKILL / "assets" / "engine" / "scenes" / f"{a.scene}.js"
    if not src.exists():
        sys.exit(f"нет сцены {src.name}. Есть: {', '.join(p.stem for p in src.parent.glob('*.js'))}")
    (d / "voice").mkdir(parents=True, exist_ok=True)
    scn = json.loads((SKILL / "assets" / "examples" / "cell.scenario.json").read_text(encoding="utf-8")) if a.example else dict(TEMPLATE)
    scn["scene"] = a.scene
    scn["slug"] = d.name
    (d / "scenario.json").write_text(json.dumps(scn, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.custom_scene:
        shutil.copy(src, d / "scene.js")
    print(f"Создано: {d}")
    print("Дальше: заполнить scenario.json" + (" и переписать scene.js" if a.custom_scene else "") + f", затем python3 {SKILL}/scripts/build.py {d}")


if __name__ == "__main__":
    main()
