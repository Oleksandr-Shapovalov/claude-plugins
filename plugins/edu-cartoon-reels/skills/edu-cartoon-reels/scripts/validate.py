#!/usr/bin/env python3
"""Проверка scenario.json до сборки.

Использование:
    python3 scripts/validate.py <папка_проекта>

Код выхода 0 = можно собирать (предупреждения не блокируют), 1 = есть ошибки.
Только стандартная библиотека Python.
"""
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ENGINE = SKILL / "assets" / "engine"
PLATFORMS = {"universal", "tiktok", "reels", "shorts"}
TRICKS = {"none", "flip", "twist"}
TIMING_KEYS = {"crouch", "jumpTime", "jumpHeight", "cameraOut", "cameraIn", "voiceDelay", "pad", "minHold", "speed", "readSpeed"}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
VOWELS = re.compile(r"[aeiouyаеєиіїоуюяёэы]", re.I)


def syllables(text: str) -> int:
    """Слоги по гласным; аббревиатуры (ДНК, ЕПС) считаем по буквам."""
    n = 0
    for tok in re.findall(r"[\w']+", text or ""):
        if tok.isupper() and len(tok) <= 5 and len(tok) > 1:
            n += len(tok)
        else:
            n += len(VOWELS.findall(tok))
    return n


def scene_file(project: Path, scn: dict) -> Path:
    own = project / "scene.js"
    return own if own.exists() else ENGINE / "scenes" / f"{scn.get('scene', 'cell')}.js"


def character_file(project: Path, scn: dict) -> Path:
    own = project / "character.js"
    kind = (scn.get("character") or {}).get("type", "teacher")
    return own if own.exists() else ENGINE / "characters" / f"{kind}.js"


def scene_stops(path: Path):
    m = re.search(r"^export\s+const\s+SCENE_INFO\s*=\s*\{.*?stops\s*:\s*\[([^\]]*)\]", path.read_text(encoding="utf-8"), re.S | re.M)
    return re.findall(r"['\"]([\w\-]+)['\"]", m.group(1)) if m else None


def validate(project: Path):
    errors, warnings = [], []
    p = project / "scenario.json"
    if not p.exists():
        return [f"нет файла {p}"], []
    try:
        scn = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"scenario.json: невалидный JSON: {e}"], []

    sf = scene_file(project, scn)
    if not sf.exists():
        errors.append(f"сцена не найдена: {sf} (положи scene.js в проект или укажи существующую в 'scene')")
    cf = character_file(project, scn)
    if not cf.exists():
        errors.append(f"персонаж не найден: {cf}")
    keys = scene_stops(sf) if sf.exists() else None
    if sf.exists() and keys is None:
        errors.append(f"{sf.name}: не найден SCENE_INFO.stops")

    if scn.get("platform", "universal") not in PLATFORMS:
        errors.append(f"platform должен быть одним из {sorted(PLATFORMS)}")
    if scn.get("lang", "uk") not in {"uk", "ru", "en"}:
        warnings.append("lang не uk/ru/en: интерфейс будет на украинском")
    if not (scn.get("title") or {}).get("line1"):
        errors.append("title.line1 обязателен (заголовок вступления)")
    for k, v in (scn.get("timing") or {}).items():
        if k not in TIMING_KEYS:
            warnings.append(f"timing.{k}: неизвестный параметр (есть: {', '.join(sorted(TIMING_KEYS))})")

    intro = scn.get("intro") or {}
    if not intro.get("voice"):
        warnings.append("intro.voice пустой: во вступлении не будет голоса")

    stops = scn.get("stops") or []
    if not 2 <= len(stops) <= 10:
        errors.append(f"stops: нужно от 2 до 10 остановок, сейчас {len(stops)}")
    for i, s in enumerate(stops):
        tag = f"stops[{i}]"
        for f in ("key", "title", "text", "color", "voice"):
            if not s.get(f):
                errors.append(f"{tag}.{f} обязателен")
        if s.get("color") and not HEX.match(s["color"]):
            errors.append(f"{tag}.color должен быть #rrggbb")
        if keys is not None and s.get("key") and s["key"] not in keys:
            errors.append(f"{tag}.key '{s['key']}' нет в сцене {sf.name} (есть: {', '.join(keys)})")
        if s.get("trick", "none") not in TRICKS:
            errors.append(f"{tag}.trick: одно из {sorted(TRICKS)}")
        if len(s.get("title", "")) > 20:
            warnings.append(f"{tag}.title длиннее 20 символов, шрифт уменьшится")
        if len(s.get("text", "")) > 110:
            warnings.append(f"{tag}.text длиннее 110 символов: карточка займёт много экрана")
        syl = syllables(s.get("voice", ""))
        if syl > 32:
            warnings.append(f"{tag}.voice: {syl} слогов (~{syl / 4.6:.1f} c). Для Reels лучше до 28")
        for k in (s.get("timing") or {}):
            if k not in TIMING_KEYS:
                warnings.append(f"{tag}.timing.{k}: неизвестный параметр")

    outro = scn.get("outro") or {}
    if not outro.get("title"):
        errors.append("outro.title обязателен")
    if keys is not None and outro.get("stand") and outro["stand"] not in keys:
        errors.append(f"outro.stand '{outro['stand']}' нет в сцене")
    if outro.get("trick", "flip") not in TRICKS:
        errors.append("outro.trick: одно из none/flip/twist")

    voice = project / "voice" / "voice.json"
    if voice.exists():
        vo = json.loads(voice.read_text(encoding="utf-8"))
        if len(vo) != len(stops) + 2:
            errors.append(f"voice/voice.json: {len(vo)} фраз, а сценарий ждёт {len(stops) + 2} (вступление + остановки + финал). Перережь голос: split_voice.py")
    return errors, warnings


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    errors, warnings = validate(Path(sys.argv[1]).resolve())
    for w in warnings:
        print("ВНИМАНИЕ:", w)
    for e in errors:
        print("ОШИБКА:", e)
    print("OK" if not errors else f"{len(errors)} ошибок")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
