#!/usr/bin/env python3
"""Печатает текст для записи голоса (по порядку, с пустой строкой между фразами).

Использование:
    python3 scripts/teleprompter.py <папка_проекта>
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate import syllables  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
scn = json.loads((Path(sys.argv[1]) / "scenario.json").read_text(encoding="utf-8"))
lines = [scn.get("intro", {}).get("voice", "")] + [s.get("voice", "") for s in scn["stops"]] + [scn.get("outro", {}).get("voice", "")]
lines = [l for l in lines if l.strip()]
print("\n\n".join(lines))
total = sum(syllables(l) for l in lines)
print(f"\n--- {len(lines)} фраз, ~{total / 4.6:.0f} c чистой речи ---", file=sys.stderr)
