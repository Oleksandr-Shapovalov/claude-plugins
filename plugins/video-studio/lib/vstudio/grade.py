"""Цветокор в терминах ползунков CapCut → 3D LUT (.cube) + фильтры резкости ffmpeg.

Шкалы как в CapCut: большинство ползунков −50…50 (0 — без изменений), резкость и чёткость 0…100.
Все цветовые и тональные правки сводятся в одну 3D LUT-таблицу (33³), поэтому применяются за один проход
и одинаково выглядят в превью и в рендере. Резкость и чёткость — локальные операции, их LUT не умеет,
они идут фильтром unsharp.

Схема пресета (json):
{
  "name": "home", "description": "...", "source": "откуда взяты цифры",
  "basic": {"temperature": 10, "tint": 0, "saturation": 4, "exposure": -2, "contrast": 5,
            "highlights": 0, "shadows": 0, "whites": 3, "blacks": -3, "brilliance": 0,
            "sharpness": 10, "clarity": 10},
  "hsl": {"orange": {"hue": 0, "saturation": -15, "lightness": 10}}
}
Цвета HSL как в CapCut: red, orange, yellow, green, aqua, blue, purple, magenta.
"""
import json
from pathlib import Path

import numpy as np

BASIC_KEYS = ["temperature", "tint", "saturation", "exposure", "contrast", "highlights", "shadows",
              "whites", "blacks", "brilliance", "sharpness", "clarity"]
HUES = {"red": 0, "orange": 30, "yellow": 58, "green": 120, "aqua": 180, "blue": 225, "purple": 270,
        "magenta": 315}
LUMA = np.array([0.2126, 0.7152, 0.0722])

# Сила ползунков подобрана так, чтобы ±50 давало заметный, но не «сломанный» результат, как в CapCut.
K = {
    "temperature": 0.0035,   # на единицу: ±17% к красному/синему каналу на краях
    "tint": 0.0030,
    "exposure": 1 / 33,      # стопы: ±1.5 EV
    "contrast": 0.0016,
    "highlights": 0.0028,
    "shadows": 0.0030,
    "whites": 0.0024,
    "blacks": 0.0020,
    "brilliance": 0.0020,
    "hsl_hue": 0.45,         # градусы на единицу: ±22°
}


def load_preset(arg: str, presets_dir: Path) -> dict:
    p = Path(arg)
    if not p.suffix:
        p = presets_dir / f"{arg}.json"
    if not p.exists():
        names = ", ".join(sorted(x.stem for x in presets_dir.glob("*.json")))
        raise SystemExit(f"ОШИБКА: пресет '{arg}' не найден. Есть: {names}")
    d = json.loads(p.read_text())
    d.setdefault("basic", {})
    d.setdefault("hsl", {})
    bad = [k for k in d["basic"] if k not in BASIC_KEYS] + [c for c in d["hsl"] if c not in HUES]
    if bad:
        raise SystemExit(f"ОШИБКА: неизвестные параметры в {p.name}: {bad}")
    return d


def apply_overrides(preset: dict, items: list) -> dict:
    """--set contrast=8 --set orange.saturation=-10"""
    for it in items or []:
        k, _, v = it.partition("=")
        k, v = k.strip(), float(v)
        if "." in k:
            c, prop = k.split(".", 1)
            if c not in HUES or prop not in ("hue", "saturation", "lightness"):
                raise SystemExit(f"ОШИБКА: --set {it}: ожидается <цвет>.hue|saturation|lightness")
            preset["hsl"].setdefault(c, {})[prop] = v
        else:
            if k not in BASIC_KEYS:
                raise SystemExit(f"ОШИБКА: --set {it}: неизвестный параметр. Есть: {', '.join(BASIC_KEYS)}")
            preset["basic"][k] = v
    return preset


def _curve(y: np.ndarray, b: dict) -> np.ndarray:
    c = b.get("contrast", 0)
    y = y - c * K["contrast"] * 0.95 * np.sin(2 * np.pi * y)          # S-кривая вокруг середины
    w_hi = np.sin(np.pi * np.clip((y - 0.35) / 0.65, 0, 1))            # света
    w_sh = np.sin(np.pi * np.clip(y / 0.65, 0, 1))                     # тени
    y = y + b.get("highlights", 0) * K["highlights"] * w_hi * 0.5
    y = y + b.get("shadows", 0) * K["shadows"] * w_sh * 0.5
    y = y + b.get("whites", 0) * K["whites"] * np.clip((y - 0.55) / 0.45, 0, 1) ** 2
    y = y + b.get("blacks", 0) * K["blacks"] * np.clip((0.45 - y) / 0.45, 0, 1) ** 2
    br = b.get("brilliance", 0)   # «гениальность»: вытянуть тени и придержать света
    y = y + br * K["brilliance"] * (0.6 * w_sh - 0.4 * w_hi) * 0.5
    return y


def tone_curve(x: np.ndarray, b: dict) -> np.ndarray:
    """Тональная кривая по яркости (гамма-кодированной): строится на сетке, делается монотонной, применяется
    интерполяцией."""
    grid = np.linspace(0, 1, 1025)
    lut = np.maximum.accumulate(np.clip(_curve(grid, b), 0, 1))
    return np.interp(x, grid, lut)


def rgb_to_hsv(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rc = np.where(m, (mx - r) / np.where(m, d, 1), 0)
    gc = np.where(m, (mx - g) / np.where(m, d, 1), 0)
    bc = np.where(m, (mx - b) / np.where(m, d, 1), 0)
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2 + rc - bc, 4 + gc - rc))
    h = np.where(m, (h / 6) % 1, 0) * 360
    s = np.where(mx > 1e-6, d / np.where(mx > 1e-6, mx, 1), 0)
    return h, s, mx


def hsv_to_rgb(h, s, v):
    h = (h % 360) / 60
    i = np.floor(h).astype(int) % 6
    f = h - np.floor(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = np.stack([
        np.choose(i, [v, q, p, p, t, v]),
        np.choose(i, [t, v, v, q, p, p]),
        np.choose(i, [p, p, t, v, v, q]),
    ], -1)
    return out


def hue_weight(h, center, width=34.0):
    d = np.abs((h - center + 180) % 360 - 180)
    return np.where(d < width, 0.5 * (1 + np.cos(np.pi * d / width)), 0.0)


def transform(rgb: np.ndarray, preset: dict) -> np.ndarray:
    """rgb: (..., 3) гамма-кодированный 0..1 → тот же формат после цветокора."""
    b = preset.get("basic", {})
    x = np.clip(rgb, 0, 1)
    lin = x ** 2.2
    # Баланс белого: температура — красный против синего, оттенок — зелёный против пурпурного
    t, tn = b.get("temperature", 0) * K["temperature"], b.get("tint", 0) * K["tint"]
    gains = np.array([1 + t, 1 - tn, 1 - t])
    gains = gains / (gains @ LUMA)                 # яркость не меняется
    lin = lin * gains * 2 ** (b.get("exposure", 0) * K["exposure"])
    x = np.clip(lin, 0, None) ** (1 / 2.2)
    x = np.clip(x, 0, 1)
    # Тон: кривая по яркости, цвет сохраняется масштабированием
    Y = x @ LUMA
    Y2 = tone_curve(Y, b)
    ratio = np.where(Y > 0.03, Y2 / np.maximum(Y, 1e-6), 1.0)
    x = np.where((Y > 0.03)[..., None], x * ratio[..., None], x + (Y2 - Y)[..., None])
    x = np.clip(x, 0, 1)
    # Насыщенность и HSL по цветам
    h, s, v = rgb_to_hsv(x)
    s = s * (1 + b.get("saturation", 0) / 100)
    for c, adj in preset.get("hsl", {}).items():
        w = hue_weight(h, HUES[c]) * np.clip(s * 3, 0, 1)   # серое и почти серое не трогаем
        h = h + adj.get("hue", 0) * K["hsl_hue"] * w
        s = s * (1 + adj.get("saturation", 0) / 100 * w)
        v = v * (1 + adj.get("lightness", 0) / 100 * 0.6 * w)
    return np.clip(hsv_to_rgb(h, np.clip(s, 0, 1), np.clip(v, 0, 1)), 0, 1)


def write_cube(preset: dict, path: Path, n: int = 33) -> Path:
    g = np.linspace(0, 1, n)
    # .cube: красный меняется быстрее всех
    b_, g_, r_ = np.meshgrid(g, g, g, indexing="ij")
    rgb = np.stack([r_, g_, b_], -1).reshape(-1, 3)
    out = transform(rgb, preset)
    lines = [f'TITLE "{preset.get("name", "preset")}"', f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    lines += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in out]
    path.write_text("\n".join(lines) + "\n")
    return path


def is_color_neutral(preset: dict) -> bool:
    b = {k: v for k, v in preset.get("basic", {}).items() if k not in ("sharpness", "clarity")}
    return not any(b.values()) and not any(any(a.values()) for a in preset.get("hsl", {}).values())


def detail_filters(preset: dict) -> list:
    """Чёткость (локальный контраст, большой радиус) и резкость (мелкие детали, только яркость)."""
    b = preset.get("basic", {})
    f = []
    cl = b.get("clarity", 0)
    if cl:
        f.append(f"unsharp=lx=13:ly=13:la={cl * 0.008:.3f}:cx=3:cy=3:ca=0")
    sh = b.get("sharpness", 0)
    if sh:
        f.append(f"unsharp=lx=5:ly=5:la={sh * 0.012:.3f}:cx=3:cy=3:ca=0")
    return f


def describe(preset: dict) -> str:
    b = ", ".join(f"{k} {v:+g}" for k, v in preset.get("basic", {}).items() if v)
    h = "; ".join(f"{c}: " + ", ".join(f"{k} {v:+g}" for k, v in a.items() if v)
                  for c, a in preset.get("hsl", {}).items() if any(a.values()))
    return b + (f" | HSL {h}" if h else "")
