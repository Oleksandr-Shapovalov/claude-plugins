#!/usr/bin/env python3
"""Текст для записи голоса: все реплики по порядку.

Использование:
    python3 scripts/teleprompter.py <проект>            # все реплики, с именами, если говорящих несколько
    python3 scripts/teleprompter.py <проект> --who maks # только реплики одной роли (запись отдельным файлом)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import load_project, load_beats, say_beats, say_text, syllables, find_asset, read_json  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("project")
ap.add_argument("--who")
a = ap.parse_args()
pd = Path(a.project).resolve()
project = load_project(pd)
says = say_beats(load_beats(pd, project)["beats"])
roles = sorted({b["who"] for b in says})
names = {}
for r, ref in (project.get("cast") or {}).items():
    p = find_asset("character", ref if isinstance(ref, str) else ref["id"], pd, project)
    names[r] = read_json(p).get("name", r) if p else r
sel = [b for b in says if not a.who or b["who"] == a.who]
multi = len(roles) > 1 and not a.who
print("\n\n".join((f"{names.get(b['who'], b['who'])}: " if multi else "") + say_text(b) for b in sel))
total = sum(syllables(say_text(b)) for b in sel)
print(f"\n--- {len(sel)} реплик, ~{total / 4.6:.0f} c чистой речи" + (f". Говорят: {', '.join(names.get(r, r) for r in roles)}" if multi else "") + " ---", file=sys.stderr)
