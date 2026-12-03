---
name: reels-core
description: Base layer of reels-studio for vertical 9:16 3D cartoon videos (Reels, YouTube Shorts, TikTok) on three.js. Plays a script of beats (enter, walk, jump, say, title, outro), handles several characters, camera shots, captions inside platform safe zones, sound effects, voice cutting with lip sync, and a 60 fps mp4 export. Use when building or editing any reels-studio video, a dialogue cartoon, or a beats project, or when another reels-studio skill points here. Also use for мультик, 3D-ролик, диалог персонажей.
compatibility: Python 3.9+ и Chrome (WebCodecs для экспорта). Для голоса и палитр scripts/setup.sh ставит numpy/scipy/soundfile/imageio-ffmpeg/pillow в локальный venv (~/.reels-studio/.venv). Страница грузит three.js и шрифт с CDN.
metadata:
  author: alex-shapovalov
  version: "0.2"
---

# reels-core: базовый слой

Агент здесь оркестратор. Тайминг, камера, позы, подписи в безопасных зонах, звук, нарезка голоса, сборка и экспорт уже реализованы кодом. Твоя работа: собрать проект (кто, где, что говорит), запустить скрипты и проверить результат.

Скрипты лежат в `scripts/` этой папки. Пути ниже даны от корня этого скилла.

## Из чего состоит ролик

| Что | Где | Описание |
|---|---|---|
| проект | `<папка>/project.json` | тема, сцена, cast, биты или content для формата |
| биты | `beats` в project.json или `beats.json` | сценарий: появление, ходьба, прыжки, реплики, заголовки. Формат: [references/beats.md](references/beats.md) |
| персонажи | библиотека `characters/<id>/character.json` | параметры внешности: [references/characters.md](references/characters.md) |
| темы | библиотека `themes/<id>.json` | цвета, карточки, шрифт, свет: [references/themes.md](references/themes.md) |
| сцены | библиотека `scenes/<id>/scene.js` | 3D-окружение и точки, куда встают персонажи: [references/scenes.md](references/scenes.md) |
| голос | `<папка>/voice/voice.json` | нарезанные реплики, делает split_voice.py: [references/voice.md](references/voice.md) |

**Библиотеки** ищутся по порядку: `library` из project.json, затем `$REELS_LIBRARY`, затем `~/reels-library`, затем встроенная `assets/library` (сцены `cell` и `stage`, персонажи `teacher-olena` и `student-maks`, тема `pastel`). Свои ассеты клади в библиотеку пользователя, а не в плагин: плагин при обновлении перезаписывается. `python3 scripts/library.py init` создаёт `~/reels-library`. Если работаешь с папкой пользователя, создай библиотеку рядом с его проектами и укажи путь в `library`.

**Форматы** (обвесы) это отдельные скиллы. Они превращают короткое описание в биты, например `teacher-explainer`. Если пользователь просит знакомый жанр, ищи подходящий формат. Если формата нет, пиши биты сам.

## Порядок работы

1. `python3 scripts/library.py list [--project <папка>]`: посмотри, какие персонажи, темы и сцены есть.
2. `python3 scripts/new_project.py <папка> --scene <id> --theme <id> --cast роль=персонаж ...` (`--format <имя>`, если идёшь через формат; `--custom-scene`, если сцену будешь писать).
3. Заполни биты или content формата. Нужен новый персонаж, тема или сцена: скиллы `reels-character`, `reels-theme`, `reels-scene`.
4. `python3 scripts/build.py <папка>`: проверка встроена, ошибки исправляй. Открой `index.html`. `?safe` показывает зоны платформ, `?clean` прячет панель.
5. Текст для записи: `python3 scripts/teleprompter.py <папка> [--who роль]`. Отдай пользователю вместе с правилами из [references/voice.md](references/voice.md).
6. Запись получена: `bash scripts/setup.sh` (один раз), затем `bash scripts/py.sh split_voice.py <запись> <папка> [--who роль]` и снова `build.py`. Разрезы с пометкой `low`/`medium` попроси проверить на слух (`voice/phrases/NN.wav`). Ручная правка через `--cuts`.
7. Экспорт делает пользователь: открывает `index.html` в Chrome и жмёт «⬇ 60 fps». Кадры рендерятся по одному ровно в 60 fps, звук офлайн, mp4 скачивается.

## Проверка глазами

Если в среде есть Playwright (или браузер, которым ты управляешь), открой `index.html?clean&safe`, вызови `window.__seek(t)` и сделай скриншоты ключевых моментов. Времена битов лежат в `window.__timeline`. Смотри, чтобы:
- на крупных планах голова была ниже плашки темы, а ноги выше карточки или субтитров;
- в two-shot влезали оба персонажа;
- персонажа не перекрывали объекты сцены.

## Частые ситуации

- **«точки нет в сцене»:** опечатка в `at`/`to` или точку не добавили в `SCENE_INFO.points` и `buildScene().points`.
- **Реплика длинная:** бит удлинится сам. Ролик длиннее ~60 c: сократи текст.
- **Плохой кадр:** правь `cam` точки в сцене, `framing` в проекте или задай `shot` у реплики.
- **Голос нарезан неправильно:** послушай `voice/phrases`, перезапусти с `--cuts t1,t2,...`.
- **Экспорт без звука:** нужен свежий Chrome. Без AAC звук пишется в Opus, Reels может его не принять.
