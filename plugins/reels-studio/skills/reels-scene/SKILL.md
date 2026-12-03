---
name: reels-scene
description: Writes a reusable three.js 3D scene for reels-studio for a new topic (solar system, volcano, kitchen, human heart, city street) with named points where characters stand, camera shots and theme-driven colors. Use when a video needs an environment that the library does not have yet, or the user asks to create, change or recolor a scene (сцена, локация, окружение для мультика).
metadata:
  author: alex-shapovalov
  version: "0.2"
---

# reels-scene: новая 3D-сцена

Это творческая часть: по контракту пишешь `scene.js`. Скрипты и контракт лежат в ядре: `../reels-core/scripts/` и `../reels-core/references/scenes.md`. Прочитай контракт целиком перед тем, как писать.

## Шаги

1. Реши, какие **точки** нужны (это объекты темы, к которым прыгает и о которых говорит персонаж), какая основа сцены (пол, платформа, «дно» мира) и что будет фоном.
2. Заготовка в библиотеке: `python3 ../reels-core/scripts/library.py new-scene <id> --from stage` (простая основа) или `--from cell` (пример сложной тематической сцены). Для разовой сцены внутри проекта используй `new_project.py --custom-scene`.
3. Перепиши `scene.js`:
   - `SCENE_INFO.points` и `points` в `buildScene`: у каждой точки `stand` (верх объекта) и `cam`;
   - `objects` с теми же ключами, тогда работают подсветка и «пружинка»;
   - цвета через `tc(theme, ключ, запасной, индекс)` из `kit.js`;
   - детерминизм: `rng(seed)`, анимация только от `t`.
4. Проверка: `python3 ../reels-core/scripts/preview.py scene <id>`. Сделай скриншоты общего плана и крупных планов. Правь `cam` точек, пока персонаж не встанет в кадр хорошо (голова ниже плашки, ноги выше карточки, объект за персонажем).
5. Подключи сцену в проект: `"scene": "<id>"`.

## Советы по стилю

- Один узнаваемый силуэт на объект: сфера, капсула, тор, трубка (CatmullRom + TubeGeometry), стопка дисков. Мелочь через `scatter`.
- Масштаб: персонаж ~1.8 единицы ростом, объекты-точки 1–4 единицы, сцена укладывается в радиус 8–9.
- Соседние точки на расстоянии 3–8 единиц, без высоких препятствий на пути прыжка.
