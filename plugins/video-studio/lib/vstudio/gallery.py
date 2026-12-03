"""Галерея вариантов: сетка картинок с подписями (headless Chrome), чтобы пользователь выбирал глазами.
И запоминание выбора пользователя между сессиями.
"""
import html
import json
import os
import tempfile
from pathlib import Path

PREFS = Path(os.environ.get("VIDEO_STUDIO_HOME", Path.home() / ".local/share/video-studio")) / "prefs.json"


def load_prefs() -> dict:
    try:
        return json.loads(PREFS.read_text())
    except (OSError, ValueError):
        return {}


def save_pref(key: str, value):
    p = load_prefs()
    p[key] = value
    PREFS.parent.mkdir(parents=True, exist_ok=True)
    PREFS.write_text(json.dumps(p, ensure_ascii=False, indent=1))


def make_gallery(items: list, out: Path, cols: int = 4, cell_w: int = 300, title: str = "") -> Path:
    """items: [(png, name, note, highlighted)] → одна PNG-сетка. highlighted — рамка «выбрано в прошлый раз»."""
    cards = []
    for i, (img, name, note, hi) in enumerate(items, 1):
        cards.append(
            f'<figure class="{"hi" if hi else ""}"><img src="{Path(img).resolve().as_uri()}">'
            f'<figcaption><b>{i}. {html.escape(name)}</b>{" · в прошлый раз" if hi else ""}'
            f'<span>{html.escape(note)}</span></figcaption></figure>')
    page = f"""<!doctype html><meta charset="utf-8"><style>
body{{margin:0;background:#141414;color:#eee;font:14px -apple-system,Helvetica,Arial,sans-serif;padding:20px}}
h1{{font-size:18px;margin:0 0 14px;font-weight:600}}
.g{{display:grid;grid-template-columns:repeat({cols},{cell_w}px);gap:14px}}
figure{{margin:0;background:#1f1f1f;border-radius:10px;overflow:hidden;border:2px solid transparent}}
figure.hi{{border-color:#ff9a3c}}
img{{display:block;width:100%}}
figcaption{{padding:8px 10px 10px;line-height:1.3}}
b{{font-size:15px}} span{{display:block;color:#aaa;font-size:12px;margin-top:3px}}
</style><body>{f"<h1>{html.escape(title)}</h1>" if title else ""}<div class="g">{"".join(cards)}</div></body>"""
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as td:
        hp = Path(td) / "g.html"
        hp.write_text(page)
        with sync_playwright() as pw:
            try:
                b = pw.chromium.launch(channel="chrome", headless=True)
            except Exception:
                b = pw.chromium.launch(headless=True)
            pg = b.new_page(viewport={"width": cols * (cell_w + 14) + 40, "height": 400})
            pg.goto(hp.as_uri())
            pg.wait_for_load_state("load")
            pg.screenshot(path=str(out), full_page=True)
            b.close()
    return out
