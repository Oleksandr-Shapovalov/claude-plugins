---
name: reels-character
description: Creates or edits a reusable cartoon character for reels-studio from a photo or a text description. Maps hair, glasses, clothes and colors to the humanoid parameters, saves it to the user's library and builds a preview video. Use when the user wants to add a character, import a photo of a person as an avatar, make a teacher/host/kid/mascot character, or change how a character looks (добавить персонажа, аватар по фото, сделать персонажа).
metadata:
  author: alex-shapovalov
  version: "0.2"
---

# reels-character: персонаж из фото или описания

Скрипты ядра: `../reels-core/scripts/` относительно этого файла. Справочник параметров: `../reels-core/references/characters.md`. Прочитай его перед подбором.

## Шаги

1. **Библиотека.** Убедись, что она есть: `python3 ../reels-core/scripts/library.py init [папка]`. По умолчанию `~/reels-library`. Если работаешь в папке пользователя, держи библиотеку там и пропиши путь через `REELS_LIBRARY` или `library` в проектах.
2. **Заготовка.** `python3 ../reels-core/scripts/library.py new-character <id> --from <ближайший шаблон> --photo <фото> --name "<Имя>" [--library <папка>]`
   - Шаблоны: `teacher-olena` (взрослая, каре, очки), `student-maks` (подросток, короткая стрижка, шорты).
   - `id` латиницей через дефис: `teacher-irina`, `kid-ostap`.
3. **Посмотри на фото и заполни `params`** в `character.json`:
   - тон кожи → `skin` (живой тон, не серый);
   - волосы → `hairStyle` + `hair` + `hairDark` (на 15–25% темнее);
   - очки, борода;
   - верх и низ → `topStyle`/`top`, `bottomStyle`/`bottom`;
   - цвет глаз → `iris`;
   - рост и возраст → `height` (ребёнок 0.8–0.9), телосложение → `build`;
   - `color` персонажа: заметный цвет из его одежды, им пишется имя в субтитрах.
   Цвета бери с фото, но чуть насыщеннее и светлее: так они смотрятся мультяшнее.
4. **Превью.** `python3 ../reels-core/scripts/preview.py character <id>` собирает демо (падение, взмах, ходьба, прыжок, карточка). Открой `index.html`, а если можешь, сделай скриншоты (`window.__seek`) и сравни с фото.
5. **Покажи пользователю** превью и спроси, что поправить. Правки вноси в `params` и пересобирай превью.

## Ограничения (говори честно)

- Стиль один на всех: мультяшный, крупная голова. Лицо один в один не повторяется, узнаваемость даёт палитра, причёска, очки и одежда.
- Если параметров не хватает (животное, робот, особый костюм), напиши свой модуль по контракту из `characters.md` и положи рядом `character.js`.
- 3D-модели по фото через ИИ-сервисы пока не подключены (запланированы как `builder: "glb"`).
