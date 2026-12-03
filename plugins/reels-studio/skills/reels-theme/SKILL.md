---
name: reels-theme
description: Creates a color theme for reels-studio videos from a picture (photo, logo, brand screenshot, moodboard) or a description, then previews it. Controls background gradient, accents, card style, font, lighting and scene colors. Use when the user wants a palette, brand colors, a different look, darker/brighter style, or a new font for their reels (тема, палитра, фирменные цвета, стиль ролика).
metadata:
  author: alex-shapovalov
  version: "0.2"
---

# reels-theme: тема и палитра

Скрипты ядра: `../reels-core/scripts/` относительно этого файла. Поля темы: `../reels-core/references/themes.md`.

## Из картинки

1. Один раз: `bash ../reels-core/scripts/setup.sh`.
2. `bash ../reels-core/scripts/py.sh palette.py <картинка> <id> [--library <папка>] [--mood pastel|vivid|dark] [--name "Название"]`
   - `pastel`: светлый воздушный фон (по умолчанию), `vivid`: насыщенный, `dark`: тёмный фон и тёмные карточки.
3. Посмотри свотчи `<id>.png` рядом с темой (Read по картинке). Если роль досталась неудачному цвету (например, accent слишком блёклый), поменяй местами руками.
4. Шрифт: при желании замени `font` на семейство Google Fonts с кириллицей (`Rubik`, `Montserrat Alternates`, `Comfortaa`, `Unbounded`…): `{ "family": "Rubik", "google": "Rubik:wght@700;800;900" }`.
5. `python3 ../reels-core/scripts/preview.py theme <id> [--character <id>]` и покажи пользователю.

## По описанию

Скопируй `pastel.json` из встроенной библиотеки (`../reels-core/assets/library/themes/`) в библиотеку пользователя под новым id и подбери цвета:
- фон из 2–3 близких светлых тонов (или тёмных для dark);
- `accent` и `accent2` контрастные друг к другу;
- текст тёмный с контрастом не ниже 7:1 к фону карточки;
- `palette` из 6 насыщенных цветов разного тона.

## Применение

В проекте: `"theme": "<id>"`. Точечные правки без новой темы: `"themeOverrides": { "accent": "#...", "scene": { "floor": "#..." } }`. Ключи `scene` для конкретной сцены перечислены в комментарии в начале её `scene.js`.
