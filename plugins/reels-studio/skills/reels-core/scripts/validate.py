#!/usr/bin/env python3
"""Проверка проекта без сборки.

Использование:
    python3 scripts/validate.py <проект>
Код выхода 0 = можно собирать (предупреждения не блокируют), 1 = есть ошибки.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reelslib import validate  # noqa: E402

if len(sys.argv) < 2:
    sys.exit(__doc__)
errors, warnings = validate(Path(sys.argv[1]).resolve())
for w in warnings:
    print("ВНИМАНИЕ:", w)
for e in errors:
    print("ОШИБКА:", e)
print("OK" if not errors else f"{len(errors)} ошибок")
sys.exit(1 if errors else 0)
