#!/usr/bin/env python3
"""Формат teacher-explainer: раскрывает project.json -> content в биты ядра (beats.json).

Использование:
    python3 scripts/expand.py <папка_проекта>

content:
  teacher: роль из cast (по умолчанию первая)
  title: {kicker, line1, line2}, topic: плашка сверху
  intro: {voice, hello, duration=2.6}
  stops: [{point, title, sub?, text, voice, trick?, color?, timing?}]
  outro: {point?, trick='flip', title, sub?, voice}
  minHold: минимальная длина остановки (прыжок + рассказ), по умолчанию 5
После expand.py запускай build.py из reels-core. Только стандартная библиотека.
"""
import json
import sys
from pathlib import Path

DEF = {"crouch": .15, "jumpTime": .75, "voiceDelay": .2, "speed": 1}


def land_time(project, stop_timing):
    t = {**DEF, **(project.get("timing") or {}), **(stop_timing or {})}
    return (t["crouch"] + t["jumpTime"]) / (t.get("speed") or 1), t["voiceDelay"]


def expand(project_dir: Path):
    project = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    c = project.get("content")
    if not c:
        sys.exit("project.json: нет 'content' для формата teacher-explainer")
    who = c.get("teacher") or next(iter(project.get("cast", {})), None)
    if not who:
        sys.exit("cast пустой: добавь учителя, например \"cast\": {\"teacher\": \"teacher-olena\"}")
    stops = c.get("stops") or []
    if len(stops) < 2:
        sys.exit("content.stops: нужно минимум 2 остановки")
    intro, outro, n = c.get("intro") or {}, c.get("outro") or {}, len(stops)
    min_hold = c.get("minHold", 5)
    title = c.get("title") or {}
    beats = [{"do": "title", **{k: title[k] for k in ("kicker", "line1", "line2") if k in title}, "dur": intro.get("duration", 2.6)},
             {"do": "enter", "who": who, "at": stops[0]["point"], "style": "drop", **({"hello": intro["hello"]} if intro.get("hello") else {}), "parallel": True}]
    if intro.get("voice"):
        beats.append({"do": "say", "who": who, "text": intro["voice"], "shot": "wide", "parallel": True, "delay": .4, "timing": {"pad": .15}})
    for i, s in enumerate(stops):
        land, vdelay = land_time(project, s.get("timing"))
        beats.append({"do": "jump", "who": who, "to": s["point"], "trick": s.get("trick", "none"), **({"timing": s["timing"]} if s.get("timing") else {})})
        card = {"index": i + 1, "total": n, "title": s.get("title", ""), "text": s.get("text", "")}
        for k in ("sub", "color"):
            if s.get(k):
                card[k] = s[k]
        beats.append({"do": "say", "who": who, "text": s["voice"], "card": card, "shot": "close",
                      "minDur": round(max(0, min_hold - land - vdelay), 3), **({"timing": s["timing"]} if s.get("timing") else {})})
    if outro:
        beats.append({"do": "jump", "who": who, "to": outro.get("point", stops[0]["point"]), "trick": outro.get("trick", "flip")})
        beats.append({"do": "outro", **{k: outro[k] for k in ("title", "sub") if k in outro}, "delay": .1})
        if outro.get("voice"):
            beats.append({"do": "say", "who": who, "text": outro["voice"], "gesture": "wave", "shot": "outro",
                          "shotTransition": {"kind": "ease", "dur": 2.6}, "delay": .3, "minDur": 3.1})
    out = {"format": "teacher-explainer", "overlay": {"topic": c.get("topic", ""), "progress": True}, "timing": {"tail": .3}, "beats": beats}
    (project_dir / "beats.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"beats.json: {len(beats)} битов, {n} остановок")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    expand(Path(sys.argv[1]).resolve())
