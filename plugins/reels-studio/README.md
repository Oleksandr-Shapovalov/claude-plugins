# reels-studio

Плагин для вертикальных 3D-мультиков (9:16) под Reels, YouTube Shorts и TikTok.

## Слои

| Скилл | Роль |
|---|---|
| `reels-core` | базовый слой: движок на three.js, биты, камера, подписи в безопасных зонах, звук, нарезка голоса, сборка в один HTML, экспорт mp4 60 fps |
| `reels-character` | персонаж из фото или описания → библиотека |
| `reels-theme` | тема из картинки или описания → библиотека |
| `reels-scene` | новая 3D-сцена под тему → библиотека |
| `teacher-explainer` | формат «учитель прыгает по объектам и объясняет» поверх ядра |

## Библиотека

Персонажи, темы и сцены пользователя живут вне плагина (по умолчанию `~/reels-library`, либо `REELS_LIBRARY`, либо `library` в project.json), поэтому переживают обновления плагина. Встроенные примеры: сцены `cell`, `stage`, персонажи `teacher-olena`, `student-maks`, тема `pastel`.

## Требования

- Python 3.9+ (сборка без зависимостей).
- Для нарезки голоса и палитр: `bash skills/reels-core/scripts/setup.sh` создаёт venv в `~/.reels-studio/.venv` (numpy, scipy, soundfile, imageio-ffmpeg, pillow). Глобально ничего не ставится.
- Chrome для экспорта (WebCodecs). three.js, шрифт и mp4-muxer грузятся с CDN.

## Быстрый старт

```bash
C=skills/reels-core/scripts
python3 $C/library.py init
python3 $C/new_project.py ~/videos/sleep --scene stage --cast olena=teacher-olena maks=student-maks
# правим beats в project.json
python3 $C/build.py ~/videos/sleep          # открыть index.html
python3 $C/teleprompter.py ~/videos/sleep   # текст для записи
bash $C/py.sh split_voice.py rec.ogg ~/videos/sleep && python3 $C/build.py ~/videos/sleep
```
