#!/usr/bin/env python3
"""Собирает проект в один самодостаточный index.html.

Использование:
    python3 scripts/build.py <папка_проекта> [--out имя.html]

Что делает:
  1. проверяет scenario.json (validate.py), при ошибках останавливается;
  2. берёт модули движка из assets/engine, сцену (scene.js проекта или assets/engine/scenes/<scene>.js)
     и персонажа (character.js проекта или assets/engine/characters/<type>.js);
  3. склеивает ES-модули в один <script type="module"> (без npm и сборщиков);
  4. вшивает scenario.json и voice/voice.json (если есть).
Результат открывается двойным кликом, работает с file://. Только стандартная библиотека.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import validate, scene_file, character_file, ENGINE, SKILL  # noqa: E402

IMPORT_RE = re.compile(r"^import\s*\{([^}]*)\}\s*from\s*['\"]\./([\w\-]+)\.js['\"];?[ \t]*$", re.M)
THREE_RE = re.compile(r"^import\s+\*\s+as\s+THREE\s+from\s+['\"]three['\"];?[ \t]*$", re.M)
EXPORT_RE = re.compile(r"^export\s+((?:async\s+)?(?:function\*?|const|let|class))\s+(\w+)", re.M)


def var(name: str) -> str:
    return "__m_" + re.sub(r"\W", "_", name)


def bundle(modules):
    """modules: список (логическое_имя, путь). Порядок = порядок зависимостей, последний = точка входа."""
    out = ["import * as THREE from 'three';"]
    known = {name for name, _ in modules}
    for name, path in modules:
        src = path.read_text(encoding="utf-8")
        if re.search(r"^export\s+default", src, re.M):
            sys.exit(f"{path.name}: 'export default' не поддерживается, используй именованные экспорты")
        src = THREE_RE.sub("", src)

        def repl(m):
            dep = m.group(2)
            if dep not in known:
                sys.exit(f"{path.name}: импорт './{dep}.js' не найден среди модулей {sorted(known)}")
            names = [x.strip() for x in m.group(1).split(",") if x.strip()]
            parts = []
            for x in names:
                if " as " in x:
                    src_name, alias = x.split(" as ")
                    parts.append(f"{src_name.strip()}: {alias.strip()}")
                else:
                    parts.append(x)
            return f"const {{ {', '.join(parts)} }} = {var(dep)};"

        src = IMPORT_RE.sub(repl, src)
        if re.search(r"^\s*import\s", src, re.M):
            sys.exit(f"{path.name}: поддерживаются только импорты вида `import {{ a }} from './x.js'` и three")
        bad = re.search(r"^export\s+(?:const|let)\s+\w+\s*=\s*[^,(\[{\n]*,\s*\w+\s*=", src, re.M)
        if bad:
            sys.exit(f"{path.name}: одна переменная на один export, разбей строку: {bad.group(0)}")
        exports = [m.group(2) for m in EXPORT_RE.finditer(src)]
        src = EXPORT_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", src)
        out.append(f"// ===== {name}: {path.name} =====")
        out.append(f"const {var(name)} = (() => {{\n{src}\nreturn {{ {', '.join(exports)} }};\n}})();")
    out.append(f"{var(modules[-1][0])}.start();")
    return "\n".join(out)


def js_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--out", default="index.html")
    a = ap.parse_args()
    project = Path(a.project).resolve()

    errors, warnings = validate(project)
    for w in warnings:
        print("ВНИМАНИЕ:", w)
    if errors:
        for e in errors:
            print("ОШИБКА:", e)
        sys.exit(1)

    scn = json.loads((project / "scenario.json").read_text(encoding="utf-8"))
    core = ENGINE / "core"
    modules = [
        ("util", core / "util.js"),
        ("safe-zones", core / "safe-zones.js"),
        ("rig", core / "rig.js"),
        ("character", character_file(project, scn)),
        ("scene", scene_file(project, scn)),
        ("engine", core / "engine.js"),
    ]
    code = bundle(modules)

    voice_path = project / "voice" / "voice.json"
    voice = json.loads(voice_path.read_text(encoding="utf-8")) if voice_path.exists() else None
    data = f"<script>window.SCENARIO={js_json(scn)};\nwindow.VOICE={js_json(voice)};</script>"

    html = (SKILL / "assets" / "template.html").read_text(encoding="utf-8")
    title = scn.get("topic") or (scn.get("title") or {}).get("line1", "Video")
    html = (html.replace("__LANG__", scn.get("lang", "uk"))
                .replace("__TITLE__", f"{title} · 3D Reels")
                .replace("<!--__DATA__-->", data)
                .replace("/*__BUNDLE__*/", code))
    out = project / a.out
    out.write_text(html, encoding="utf-8")
    print(f"Собрано: {out} ({out.stat().st_size // 1024} KB)" + (" с озвучкой" if voice else " без озвучки (тайминг по оценке длины фраз)"))


if __name__ == "__main__":
    main()
