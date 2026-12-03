#!/usr/bin/env python3
"""Генерирует алфавит-спрайт из «материальных» букв (мех, пена...) локальной моделью Z-Image-Turbo (img2img).

Запуск (из корня скилла):
  ~/.local/share/video-studio/venv/bin/python scripts/make_glyphs.py --out presets/<name>/glyphs --color "#f6a9c0" \
      --prompt "long shaggy soft pastel pink faux fur"
  ... --only "ЖШ5" --seed 20            # перегенерировать отдельные символы
  ... --sheet-only                      # пересобрать контакт-лист

Как работает:
  1. Каждая буква рисуется шрифтом Nunito Black базовым цветом материала с мягким объёмом и тенью на белом поле
     768x768 с ФИКСИРОВАННОЙ базовой линией — у всех спрайтов одинаковые линия и высота, форма кириллицы точная.
  2. Z-Image-Turbo перерисовывает её (img2img, --strength ~0.35): силуэт сохраняется, поверх появляется материал.
     ControlNet по контуру не используем: с ним модель рисует гладкую букву на меховой подложке.
  3. rembg (BiRefNet) вырезает фон. Пробуется до --variants seed подряд; score сравнивает силуэт с формой буквы
     и штрафует лишнее (подложку, ореол) — берётся лучший, ниже --good помечается «ПРОВЕРЬ».
  4. Кроп по горизонтали, по вертикали — общая полоса; manifest.json и sheet.png для проверки глазами.
Модель (~31 ГБ) качается в кэш Hugging Face при первом запуске; ~40–60 с на вариант на M5 Pro.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

SKILL = Path(__file__).resolve().parent.parent
FONT = SKILL / "assets" / "fonts" / "Nunito-wght.ttf"
CHARS = "АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ0123456789-!?'"
S = 768                 # размер поля генерации
BASELINE = 560          # базовая линия на поле
FONT_PX = 440
BAND = (100, 700)       # общая вертикальная полоса кропа: диакритика сверху, хвосты Щ/Ц снизу


def template(ch: str, color: str, mask_path: Path, init_path: Path):
    f = ImageFont.truetype(str(FONT), FONT_PX)
    try:
        f.set_variation_by_axes([1000])
    except Exception:
        pass
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    d.text(((S - d.textlength(ch, font=f)) / 2, BASELINE), ch, font=f, fill=255, anchor="ls")
    m = m.filter(ImageFilter.MaxFilter(5))
    m.save(mask_path)
    # Заготовка: базовый цвет, к центру штриха светлее, к краю темнее (объём) + мягкая тень на белом.
    r, g, b = ImageColor.getrgb(color)
    dome = m.filter(ImageFilter.GaussianBlur(16))
    shade = [dome.point(lambda v, c=c: int(max(0, min(255, c * (0.72 + 0.4 * v / 255))))) for c in (r, g, b)]
    base = Image.new("RGB", (S, S), (248, 248, 248))
    sh = ImageChops.offset(m.filter(ImageFilter.GaussianBlur(12)), 6, 14)
    base.paste((205, 200, 200), mask=sh.point(lambda v: int(v * 0.5)))
    base.paste(Image.merge("RGB", shade), mask=m)
    base.save(init_path)


def fname(ch: str) -> str:
    return f"u{ord(ch):04x}.png"


def score(rgba: Image.Image, mask_path: Path) -> float:
    """Доля формы буквы, покрытая материалом, минус штраф за лишнее дальше ~20px от формы
    (подложка, плитка, ореол). Ворс по краю допускается."""
    import numpy as np
    mk = Image.open(mask_path)
    m = np.array(mk) > 128
    near = np.array(mk.filter(ImageFilter.MaxFilter(41))) > 128
    a = np.array(rgba.getchannel("A")) > 128
    cover = (a & m).sum() / max(1, m.sum())
    extra = (a & ~near).sum() / max(1, m.sum())
    return round(float(cover - 2.0 * extra), 3)


def crop_band(rgba: Image.Image):
    band = rgba.crop((0, BAND[0], S, BAND[1]))
    alpha = band.getchannel("A").point(lambda a: 255 if a > 24 else 0)
    bbox = alpha.getbbox()
    if not bbox:
        return None
    pad = 6
    return band.crop((max(0, bbox[0] - pad), 0, min(S, bbox[2] + pad), band.height))


def sheet(out: Path, manifest: dict):
    items = [(c, out / m["file"]) for c, m in manifest["glyphs"].items() if (out / m["file"]).exists()]
    if not items:
        return
    cell_h, cols = 150, 10
    thumbs = []
    for c, p in sorted(items, key=lambda x: CHARS.index(x[0]) if x[0] in CHARS else 999):
        im = Image.open(p)
        thumbs.append(im.resize((max(1, int(im.width * cell_h / im.height)), cell_h)))
    cell_w = max(t.width for t in thumbs) + 10
    rows = (len(thumbs) + cols - 1) // cols
    sh = Image.new("RGB", (cols * cell_w, rows * (cell_h + 10)), (92, 96, 104))
    for i, t in enumerate(thumbs):
        x, y = (i % cols) * cell_w + (cell_w - t.width) // 2, (i // cols) * (cell_h + 10) + 5
        sh.paste(t, (x, y), t)
    sh.save(out / "sheet.png")
    print(f"SHEET: {out / 'sheet.png'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="папка glyphs внутри пресета")
    ap.add_argument("--prompt", help="описание материала, напр. 'long shaggy soft pastel pink faux fur'")
    ap.add_argument("--color", default="#f6a9c0", help="базовый цвет заготовки (цвет материала)")
    ap.add_argument("--only", help="только эти символы (перегенерация)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--variants", type=int, default=3, help="сколько seed пробовать на символ (берётся лучший)")
    ap.add_argument("--good", type=float, default=0.8, help="score, после которого варианты не перебираются")
    ap.add_argument("--steps", type=int, default=9)
    ap.add_argument("--strength", type=float, default=0.35, help="влияние заготовки: меньше — больше материала, "
                                                                 "но форма плывёт; 0.3–0.45")
    ap.add_argument("--quantize", type=int, default=8)
    ap.add_argument("--sheet-only", action="store_true")
    a = ap.parse_args()

    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    mpath = out / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {"band": list(BAND), "glyphs": {}}
    # доля высоты спрайта от верха до базовой линии — рендер выравнивает по ней
    manifest["baseline"] = round((BASELINE - BAND[0]) / (BAND[1] - BAND[0]), 4)
    if a.sheet_only:
        sheet(out, manifest)
        return
    if not a.prompt:
        sys.exit("Нужен --prompt (описание материала)")
    chars = a.only or CHARS
    bad = [c for c in chars if c not in CHARS]
    if bad:
        sys.exit(f"Нет в наборе: {bad}")

    import mlx.core as mx
    from mflux.models.z_image.variants.z_image import ZImage
    from rembg import new_session, remove

    print("загружаю модель...", file=sys.stderr)
    model = ZImage(quantize=a.quantize)
    session = new_session("birefnet-general")
    tmp = out / "_tmp"
    tmp.mkdir(exist_ok=True)
    manifest["prompt"], manifest["color"], manifest["strength"] = a.prompt, a.color, a.strength

    for i, ch in enumerate(chars):
        st = time.time()
        mask, init = tmp / f"mask_{ord(ch):04x}.png", tmp / f"init_{ord(ch):04x}.png"
        template(ch, a.color, mask, init)
        kind = "digit" if ch.isdigit() else "punctuation mark" if not ch.isalpha() else "capital letter"
        # Без отрицаний в промпте: «no plate/no border» диффузия читает как просьбу это нарисовать.
        prompt = (f"A single {kind} completely covered in {a.prompt}, the material all over the {kind} surface, "
                  f"3D {kind}, isolated on a plain pure white background, soft studio lighting, gentle soft shadow "
                  f"beneath, macro product photography, high detail")
        best = None
        for seed in range(a.seed, a.seed + a.variants):
            img = model.generate_image(seed=seed, prompt=prompt, num_inference_steps=a.steps, width=S, height=S,
                                       image_path=str(init), image_strength=a.strength)
            pil = (img.image if hasattr(img, "image") else img).convert("RGB")
            del img
            mx.clear_cache()  # без этого кэш MLX растёт и каждая следующая буква генерируется в разы дольше
            t_gen = time.time() - st
            pil.save(tmp / f"raw_{ord(ch):04x}_{seed}.png")
            rgba = remove(pil, session=session)
            sc = score(rgba, mask)
            if best is None or sc > best[0]:
                best = (sc, seed, rgba)
            if sc >= a.good:  # уже хорошо — не тратим время на остальные варианты
                break
        sc, seed, rgba = best
        g = crop_band(rgba)
        if g is None:
            print(f"  {ch}: пустой вырез, пропуск", file=sys.stderr)
            continue
        g.save(out / fname(ch))
        manifest["glyphs"][ch] = {"file": fname(ch), "w": g.width, "h": g.height, "seed": seed, "score": sc}
        mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=1))
        flag = "  <- ПРОВЕРЬ" if sc < a.good else ""
        print(f"[{i + 1}/{len(chars)}] {ch}  seed={seed} score={sc}  {time.time() - st:.0f}s (gen {t_gen:.0f}s){flag}", flush=True)
    sheet(out, manifest)


if __name__ == "__main__":
    main()
