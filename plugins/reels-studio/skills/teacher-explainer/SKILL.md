---
name: teacher-explainer
description: Format on top of reels-core for an educational explainer reel. A teacher character jumps between objects of a topic (cell organelles, planets, parts of an engine) and explains each one with a numbered card, an intro title and a final card. Use when the user wants an explainer, lesson, "how X works", "what's inside X", обучающий рилс, учитель объясняет, біологія/хімія/фізика просто.
metadata:
  author: alex-shapovalov
  version: "0.2"
---

# teacher-explainer: учитель объясняет тему по шагам

Это формат (обвес) поверх `reels-core`. Ты пишешь короткий `content`, скрипт превращает его в биты, а дальше всё делает ядро. Скрипты ядра лежат в соседней папке скилла: `../reels-core/scripts/` относительно этого файла.

## Шаги

1. Проект:
   `python3 ../reels-core/scripts/new_project.py <папка> --format teacher-explainer --scene <сцена> --theme <тема> --cast teacher=<персонаж>`
   - Тема из готовых сцен (клетка: `cell`) или нужна новая сцена: скилл `reels-scene` (её точки = остановки).
   - Учитель: `teacher-olena` или свой из `reels-character`.
2. Заполни `content` в project.json по [references/content.md](references/content.md). Правила текста:
   - 4–7 остановок, на каждую одна мысль.
   - `voice` до ~28 слогов (~6 c), `text` на карточке до ~100 символов, можно короче голоса.
   - Простые слова, понятно детям и взрослым.
   - Если пользователь не дал текст, предложи свой и покажи до сборки.
3. `python3 scripts/expand.py <папка>`: пишет `beats.json`. Перезапускай после каждой правки `content`.
4. `python3 ../reels-core/scripts/build.py <папка>`, открой `index.html`, проверь.
5. Голос, экспорт и проверка как в `reels-core` (teleprompter → запись → split_voice → build → «⬇ 60 fps»).

## Что делает формат

- **Вступление:** заголовок `title`, учитель падает на первую точку с облачком `hello`, звучит `intro.voice` на общем плане.
- **Каждая остановка:** прыжок (камера отъезжает и наезжает), реплика на крупном плане, карточка «N / всего», подсветка и «пружинка» объекта, точка прогресса.
- **Финал:** прыжок с сальто на `outro.point`, финальная карточка с точками всех остановок, взмах рукой.

Тонкая настройка темпа: `timing` в project.json (глобально) и `stops[i].timing` (таблица в `../reels-core/references/beats.md`). Если чего-то не хватает (второй персонаж, ходьба, особый план), допиши биты в `beats.json` после expand или переходи на чистые биты ядра.
