"""Общие функции скриптов reels-core: поиск ассетов в библиотеках, загрузка проекта и битов, проверка.

Порядок поиска ассетов (персонажи, темы, сцены):
  1. "library" из project.json (путь относительно папки проекта)
  2. переменная окружения REELS_LIBRARY
  3. ~/reels-library
  4. встроенная библиотека плагина: reels-core/assets/library
Только стандартная библиотека Python.
"""
import json
import os
import re
from pathlib import Path

CORE = Path(__file__).resolve().parent.parent
ENGINE = CORE / "assets" / "engine"
BUILTIN_LIB = CORE / "assets" / "library"
PLATFORMS = {"universal", "tiktok", "reels", "shorts"}
TRICKS = {"none", "flip", "twist"}
BEAT_TYPES = {"title", "enter", "jump", "walk", "say", "wait", "outro", "camera"}
TIMING_KEYS = {"crouch", "jumpTime", "jumpHeight", "cameraOut", "cameraIn", "voiceDelay", "pad", "speed", "readSpeed", "walkSpeed", "tail"}
VOWELS = re.compile(r"[aeiouyаеєиіїоуюяёэы]", re.I)


def syllables(text: str) -> int:
    """Слоги по гласным; аббревиатуры КАПСОМ (ДНК, ЕПС) считаются по буквам."""
    n = 0
    for tok in re.findall(r"[^\W\d_']+", text or ""):
        n += len(tok) if 1 < len(tok) <= 5 and tok.isupper() else len(VOWELS.findall(tok))
    return n


def read_json(p: Path):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def write_json(p: Path, obj, compact=False):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) if compact else json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def library_paths(project_dir: Path = None, project: dict = None):
    out = []
    if project and project.get("library"):
        out.append((Path(project_dir) / project["library"]).resolve())
    if os.environ.get("REELS_LIBRARY"):
        out.append(Path(os.environ["REELS_LIBRARY"]).expanduser().resolve())
    out.append(Path("~/reels-library").expanduser())
    out.append(BUILTIN_LIB)
    seen, res = set(), []
    for p in out:
        if p not in seen:
            seen.add(p)
            res.append(p)
    return res


def find_asset(kind: str, ident: str, project_dir=None, project=None):
    """kind: character | theme | scene. ident может быть путём ('./scene.js', '../chars/x')."""
    if ident.startswith(".") or ident.startswith("/"):
        p = (Path(project_dir) / ident).resolve() if project_dir else Path(ident).resolve()
        if kind == "character" and p.is_dir():
            p = p / "character.json"
        if kind == "scene" and p.is_dir():
            p = p / "scene.js"
        return p if p.exists() else None
    rel = {"character": f"characters/{ident}/character.json", "theme": f"themes/{ident}.json", "scene": f"scenes/{ident}/scene.js"}[kind]
    for lib in library_paths(project_dir, project):
        p = lib / rel
        if p.exists():
            return p
    return None


def list_assets(kind: str, project_dir=None, project=None):
    res = {}
    for lib in reversed(library_paths(project_dir, project)):
        if kind == "character":
            for p in (lib / "characters").glob("*/character.json"):
                res[p.parent.name] = p
        elif kind == "theme":
            for p in (lib / "themes").glob("*.json"):
                res[p.stem] = p
        else:
            for p in (lib / "scenes").glob("*/scene.js"):
                res[p.parent.name] = p
    return res


def scene_points(path: Path):
    src = Path(path).read_text(encoding="utf-8")
    m = re.search(r"^export\s+const\s+SCENE_INFO\s*=\s*\{.*?(?:points|stops)\s*:\s*\[([^\]]*)\]", src, re.S | re.M)
    return re.findall(r"['\"]([\w\-]+)['\"]", m.group(1)) if m else None


def load_project(project_dir: Path):
    project_dir = Path(project_dir)
    p = project_dir / "project.json"
    if not p.exists():
        raise SystemExit(f"нет {p}")
    return read_json(p)


def load_beats(project_dir: Path, project: dict):
    """Биты из project.json или из beats.json (его пишет скрипт формата). Возвращает dict {beats, overlay, timing, framing}."""
    if project.get("beats"):
        return {"beats": project["beats"], "overlay": project.get("overlay", {}), "timing": {}, "framing": {}}
    bj = Path(project_dir) / "beats.json"
    if bj.exists():
        d = read_json(bj)
        return {"beats": d.get("beats", []), "overlay": d.get("overlay", {}), "timing": d.get("timing", {}), "framing": d.get("framing", {})}
    fmt = project.get("format")
    hint = f" Запусти скрипт формата '{fmt}' (expand.py), он создаст beats.json." if fmt else ""
    raise SystemExit(f"нет битов: ни 'beats' в project.json, ни beats.json.{hint}")


def say_beats(beats):
    return [b for b in beats if b.get("do") == "say" or ("say" in b and "do" not in b)]


def say_text(b):
    return b.get("text", b.get("say", ""))


def validate(project_dir: Path):
    project_dir = Path(project_dir)
    errors, warnings = [], []
    try:
        project = load_project(project_dir)
    except SystemExit as e:
        return [str(e)], []
    except json.JSONDecodeError as e:
        return [f"project.json: невалидный JSON: {e}"], []
    if project.get("platform", "universal") not in PLATFORMS:
        errors.append(f"platform: одно из {sorted(PLATFORMS)}")
    theme_id = project.get("theme", "pastel")
    if isinstance(theme_id, str) and not find_asset("theme", theme_id, project_dir, project):
        errors.append(f"тема '{theme_id}' не найдена (есть: {', '.join(list_assets('theme', project_dir, project))})")
    scene = find_asset("scene", project.get("scene", ""), project_dir, project) if project.get("scene") else None
    if not scene:
        errors.append(f"сцена '{project.get('scene')}' не найдена (есть: {', '.join(list_assets('scene', project_dir, project))})")
    points = scene_points(scene) if scene else None
    if scene and points is None:
        errors.append(f"{scene}: не найден SCENE_INFO.points")
    cast = project.get("cast") or {}
    if not cast:
        errors.append("cast пустой: нужен хотя бы один персонаж {роль: id}")
    for role, cid in cast.items():
        ident = cid if isinstance(cid, str) else cid.get("id", "")
        if not find_asset("character", ident, project_dir, project):
            errors.append(f"cast.{role}: персонаж '{ident}' не найден (есть: {', '.join(list_assets('character', project_dir, project))})")
    for k in (project.get("timing") or {}):
        if k not in TIMING_KEYS:
            warnings.append(f"timing.{k}: неизвестный параметр")
    try:
        bd = load_beats(project_dir, project)
    except SystemExit as e:
        errors.append(str(e))
        return errors, warnings
    beats = bd["beats"]
    entered = {r for r, c in cast.items() if isinstance(c, dict) and c.get("at")}
    for i, b in enumerate(beats):
        t = b.get("do", "say" if "say" in b else None)
        tag = f"beats[{i}] ({t})"
        if t not in BEAT_TYPES:
            errors.append(f"{tag}: неизвестный тип, есть {sorted(BEAT_TYPES)}")
            continue
        who = b.get("who")
        if t in {"enter", "jump", "walk", "say"} and who not in cast:
            errors.append(f"{tag}: who='{who}' нет в cast")
        if t == "enter":
            entered.add(who)
        if t in {"jump", "walk"} and who not in entered:
            errors.append(f"{tag}: '{who}' двигается до появления (нужен enter или cast.{who}.at)")
        for key in ("at", "to"):
            v = b.get(key)
            if isinstance(v, str) and points is not None and v not in points:
                errors.append(f"{tag}: точки '{v}' нет в сцене (есть: {', '.join(points)})")
        if t == "jump" and b.get("trick", "none") not in TRICKS:
            errors.append(f"{tag}: trick одно из {sorted(TRICKS)}")
        if t == "say":
            txt = say_text(b)
            if not txt.strip():
                errors.append(f"{tag}: пустой текст реплики")
            if syllables(txt) > 34:
                warnings.append(f"{tag}: {syllables(txt)} слогов (~{syllables(txt) / 4.6:.1f} c), для коротких видео лучше до 28")
            card = b.get("card")
            if card:
                if len(card.get("text", "")) > 110:
                    warnings.append(f"{tag}: card.text длиннее 110 символов")
                if card.get("color") and not re.match(r"^#[0-9a-fA-F]{6}$", card["color"]):
                    errors.append(f"{tag}: card.color должен быть #rrggbb")
        for k in (b.get("timing") or {}):
            if k not in TIMING_KEYS:
                warnings.append(f"{tag}: timing.{k} неизвестен")
    vj = project_dir / "voice" / "voice.json"
    if vj.exists():
        n = len(read_json(vj))
        if n != len(say_beats(beats)):
            errors.append(f"voice/voice.json: {n} фраз, а реплик {len(say_beats(beats))}. Перережь голос (split_voice.py)")
    return errors, warnings
