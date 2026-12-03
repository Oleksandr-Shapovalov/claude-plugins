#!/usr/bin/env python3
"""Собирает проект в один самодостаточный index.html.

Использование:
    python3 scripts/build.py <папка_проекта> [--out index.html]

Шаги: проверка (reelslib.validate) -> поиск темы/сцены/персонажей в библиотеках -> склейка ES-модулей движка,
сцены и билдеров персонажей в один <script type="module"> -> вшивание проекта, битов и voice/voice.json.
Результат открывается двойным кликом (file://). Только стандартная библиотека.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import CORE, ENGINE, validate, load_project, load_beats, find_asset, read_json  # noqa: E402

IMPORT_RE = re.compile(r"^import\s*\{([^}]*)\}\s*from\s*['\"]\./([\w\-]+)\.js['\"];?[ \t]*$", re.M)
THREE_RE = re.compile(r"^import\s+\*\s+as\s+THREE\s+from\s+['\"]three['\"];?[ \t]*$", re.M)
EXPORT_RE = re.compile(r"^export\s+((?:async\s+)?(?:function\*?|const|let|class))\s+(\w+)", re.M)
MULTI_RE = re.compile(r"^export\s+(?:const|let)\s+\w+\s*=\s*[^,(\[{\n]*,\s*\w+\s*=", re.M)


def var(name: str) -> str:
    return "__m_" + re.sub(r"\W", "_", name)


def bundle(modules):
    """modules: [(логическое_имя, исходник, подпись)]. Порядок = зависимости, последний = точка входа (start())."""
    out = ["import * as THREE from 'three';"]
    known = {name for name, _, _ in modules}
    for name, src, label in modules:
        if re.search(r"^export\s+default", src, re.M):
            sys.exit(f"{label}: 'export default' не поддерживается, используй именованные экспорты")
        bad = MULTI_RE.search(src)
        if bad:
            sys.exit(f"{label}: одна переменная на один export: {bad.group(0)}")
        src = THREE_RE.sub("", src)

        def repl(m):
            dep = m.group(2)
            if dep not in known:
                sys.exit(f"{label}: импорт './{dep}.js' не найден. Доступны: {sorted(known)}")
            parts = []
            for x in [x.strip() for x in m.group(1).split(",") if x.strip()]:
                if " as " in x:
                    a, b = x.split(" as ")
                    parts.append(f"{a.strip()}: {b.strip()}")
                else:
                    parts.append(x)
            return f"const {{ {', '.join(parts)} }} = {var(dep)};"

        src = IMPORT_RE.sub(repl, src)
        if re.search(r"^\s*import\s", src, re.M):
            sys.exit(f"{label}: поддерживаются только `import {{ a }} from './x.js'` и `import * as THREE from 'three'`")
        exports = [m.group(2) for m in EXPORT_RE.finditer(src)]
        src = EXPORT_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", src)
        out.append(f"// ===== {name} ({label}) =====\nconst {var(name)} = (() => {{\n{src}\nreturn {{ {', '.join(exports)} }};\n}})();")
    out.append(f"{var(modules[-1][0])}.start();")
    return "\n".join(out)


def js_json(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def build(project_dir: Path, out_name="index.html", quiet=False):
    project_dir = Path(project_dir).resolve()
    errors, warnings = validate(project_dir)
    for w in warnings:
        print("ВНИМАНИЕ:", w)
    if errors:
        for e in errors:
            print("ОШИБКА:", e)
        sys.exit(1)
    project = load_project(project_dir)
    bd = load_beats(project_dir, project)

    theme = project.get("theme", "pastel")
    theme = read_json(find_asset("theme", theme, project_dir, project)) if isinstance(theme, str) else theme
    for k, v in (project.get("themeOverrides") or {}).items():
        theme[k] = {**theme.get(k, {}), **v} if isinstance(v, dict) and isinstance(theme.get(k), dict) else v

    # персонажи и их билдеры
    cast, builders = {}, {"humanoid": ("humanoid", (ENGINE / "humanoid.js").read_text(encoding="utf-8"), "humanoid.js")}
    for role, ref in (project.get("cast") or {}).items():
        ident = ref if isinstance(ref, str) else ref["id"]
        cpath = find_asset("character", ident, project_dir, project)
        ch = read_json(cpath)
        entry = {"name": ch.get("name", role), "color": ch.get("color"), "params": {**ch.get("params", {}), **(ref.get("params", {}) if isinstance(ref, dict) else {})}}
        if isinstance(ref, dict) and ref.get("at"):
            entry["at"] = ref["at"]
        if ch.get("module"):
            mid = "char_" + re.sub(r"\W", "_", ch.get("id", ident))
            builders[mid] = (mid, (cpath.parent / ch["module"]).read_text(encoding="utf-8"), f"{ident}/{ch['module']}")
            entry["builder"] = mid
        else:
            entry["builder"] = ch.get("builder", "humanoid")
            if entry["builder"] != "humanoid":
                sys.exit(f"персонаж {ident}: неизвестный builder '{entry['builder']}' (есть humanoid или свой module)")
        cast[role] = entry
    reg_lines = [f"import {{ createCharacter as b_{i} }} from './{mod}.js';" for i, (mod, _, _) in enumerate(builders.values())]
    reg_lines.append("export const BUILDERS = { " + ", ".join(f"'{k}': b_{i}" for i, k in enumerate(builders)) + " };")

    scene_path = find_asset("scene", project["scene"], project_dir, project)
    rd = lambda n: (ENGINE / n).read_text(encoding="utf-8")
    modules = [("util", rd("util.js"), "util.js"), ("safe-zones", rd("safe-zones.js"), "safe-zones.js"),
               ("rig", rd("rig.js"), "rig.js"), ("kit", rd("kit.js"), "kit.js")]
    modules += list(builders.values())
    modules += [("characters", "\n".join(reg_lines), "реестр персонажей"),
                ("scene", scene_path.read_text(encoding="utf-8"), str(scene_path)),
                ("engine", rd("engine.js"), "engine.js")]
    code = bundle(modules)

    keep = ("slug", "lang", "platform", "timing", "overlay", "framing", "audio", "export", "camera")
    reel = {"project": {k: project[k] for k in keep if k in project}, "beats": bd["beats"], "overlay": bd["overlay"],
            "timing": bd["timing"], "framing": bd["framing"], "theme": theme, "cast": cast}
    vj = project_dir / "voice" / "voice.json"
    voice = read_json(vj) if vj.exists() else None
    data = f"<script>window.REEL={js_json(reel)};\nwindow.VOICE={js_json(voice)};</script>"

    font = (theme.get("font") or {}).get("google") or "Nunito:wght@700;800;900"
    font_link = f'<link href="https://fonts.googleapis.com/css2?family={font.replace(" ", "+")}&display=swap" rel="stylesheet">'
    html = (CORE / "assets" / "template.html").read_text(encoding="utf-8")
    title = (bd["overlay"] or {}).get("topic") or project.get("slug", "Reel")
    html = (html.replace("__LANG__", project.get("lang", "uk")).replace("__TITLE__", f"{title} · 3D Reels")
            .replace("__FONT_LINK__", font_link).replace("<!--__DATA__-->", data).replace("/*__BUNDLE__*/", code))
    out = project_dir / out_name
    out.write_text(html, encoding="utf-8")
    if not quiet:
        print(f"Собрано: {out} ({out.stat().st_size // 1024} KB)" + (" с озвучкой" if voice else " без озвучки (тайминг по оценке длины реплик)"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--out", default="index.html")
    a = ap.parse_args()
    build(Path(a.project), a.out)


if __name__ == "__main__":
    main()
