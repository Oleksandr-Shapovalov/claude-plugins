#!/usr/bin/env python3
"""Библиотека ассетов: персонажи, темы, сцены. Живёт вне плагина, переиспользуется между проектами.

Использование:
    python3 scripts/library.py init [папка]                         # создать библиотеку (по умолчанию ~/reels-library)
    python3 scripts/library.py list [--project папка]               # что доступно с учётом всех библиотек
    python3 scripts/library.py new-character <id> [--from teacher-olena] [--library папка] [--photo фото.jpg] [--name Имя]
    python3 scripts/library.py new-scene <id> [--from stage] [--library папка]

Порядок поиска: library из project.json -> $REELS_LIBRARY -> ~/reels-library -> встроенная библиотека плагина.
Только стандартная библиотека Python.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import BUILTIN_LIB, list_assets, library_paths, find_asset, read_json, write_json, load_project  # noqa: E402

DEFAULT = Path("~/reels-library").expanduser()


def cmd_init(a):
    lib = Path(a.dir or DEFAULT).expanduser()
    for sub in ("characters", "themes", "scenes"):
        (lib / sub).mkdir(parents=True, exist_ok=True)
    readme = lib / "README.md"
    if not readme.exists():
        readme.write_text("# Библиотека reels-studio\n\n- characters/<id>/character.json (+ photo, module.js)\n- themes/<id>.json\n- scenes/<id>/scene.js\n\nСоздаётся и пополняется скриптами плагина. Проекты ссылаются на ассеты по id.\n", encoding="utf-8")
    print(f"Библиотека: {lib}")


def cmd_list(a):
    pd = Path(a.project).resolve() if a.project else None
    proj = load_project(pd) if pd else None
    print("Библиотеки (по приоритету):")
    for p in library_paths(pd, proj):
        print(f"  {'✓' if p.exists() else '·'} {p}")
    for kind, title in (("character", "Персонажи"), ("theme", "Темы"), ("scene", "Сцены")):
        items = list_assets(kind, pd, proj)
        print(f"\n{title}:")
        for k, p in sorted(items.items()):
            extra = ""
            if kind == "character":
                d = read_json(p)
                extra = f" — {d.get('name', '')} ({d.get('builder', 'module' if d.get('module') else 'humanoid')})"
            if kind == "theme":
                extra = f" — {read_json(p).get('name', '')}"
            print(f"  {k}{extra}  [{p.parent if kind != 'theme' else p.parent}]")


def cmd_new_character(a):
    lib = Path(a.library or DEFAULT).expanduser()
    dst = lib / "characters" / a.id
    if dst.exists():
        sys.exit(f"{dst} уже есть")
    src = find_asset("character", a.src)
    if not src:
        sys.exit(f"шаблон {a.src} не найден")
    dst.mkdir(parents=True)
    ch = read_json(src)
    ch.update({"id": a.id, "name": a.name or a.id})
    ch.pop("photo", None)
    if a.photo:
        ext = Path(a.photo).suffix.lower() or ".jpg"
        shutil.copy(a.photo, dst / f"photo{ext}")
        ch["photo"] = f"photo{ext}"
    write_json(dst / "character.json", ch)
    print(f"Персонаж: {dst / 'character.json'} (скопирован с {a.src}, правь params)")


def cmd_new_scene(a):
    lib = Path(a.library or DEFAULT).expanduser()
    dst = lib / "scenes" / a.id
    if dst.exists():
        sys.exit(f"{dst} уже есть")
    src = find_asset("scene", a.src)
    if not src:
        sys.exit(f"шаблон сцены {a.src} не найден")
    dst.mkdir(parents=True)
    txt = src.read_text(encoding="utf-8").replace(f"name: '{a.src}'", f"name: '{a.id}'")
    (dst / "scene.js").write_text(txt, encoding="utf-8")
    print(f"Сцена: {dst / 'scene.js'} (копия {a.src}, переписывай под тему)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("dir", nargs="?"); p.set_defaults(f=cmd_init)
    p = sp.add_parser("list"); p.add_argument("--project"); p.set_defaults(f=cmd_list)
    p = sp.add_parser("new-character"); p.add_argument("id"); p.add_argument("--from", dest="src", default="teacher-olena")
    p.add_argument("--library"); p.add_argument("--photo"); p.add_argument("--name"); p.set_defaults(f=cmd_new_character)
    p = sp.add_parser("new-scene"); p.add_argument("id"); p.add_argument("--from", dest="src", default="stage"); p.add_argument("--library"); p.set_defaults(f=cmd_new_scene)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
