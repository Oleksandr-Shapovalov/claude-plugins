# Персонажи

Папка `characters/<id>/` в библиотеке: `character.json`, фото-референс (необязательно), свой модуль (необязательно).

```json
{ "id": "teacher-olena", "name": "Олена", "builder": "humanoid", "color": "#ff4f86", "photo": "photo.png",
  "params": { "hairStyle": "bob", "hair": "#e9b85a", "glasses": true, "topStyle": "halter", "top": "#6f4a3c" } }
```

- `name`: имя в субтитрах.
- `color`: цвет имени и облачка.
- В проекте: `"cast": { "роль": "id" }` или `{ "роль": { "id": "...", "at": "точка", "params": { ...переопределения } } }`.

## Параметры humanoid

| Параметр | По умолч. | Варианты |
|---|---|---|
| `skin` | `#f6c5a3` | тон кожи |
| `hair` / `hairDark` | `#e9b85a` / `#c9923a` | волосы / брови и борода |
| `hairStyle` | `bob` | `bob` каре, `long` ниже плеч, `bun` пучок, `ponytail` хвост, `short` короткая, `bald` без волос |
| `beard` | `none` | `none` \| `stubble` \| `full` |
| `iris` | `#22b0b5` | цвет глаз |
| `lip` | `#d6646a` | |
| `glasses` | `false` | круглые очки |
| `blush` | `true` | румянец |
| `topStyle` | `tee` | `halter` открытые плечи, `tee` футболка, `shirt` рубашка (длинный рукав, воротник), `dress` платье |
| `top` / `topAccent` | `#6f4a3c` / `#ffffff` | верх / воротник и пуговицы |
| `bottomStyle` | `pants` | `pants` брюки, `skirt` юбка, `shorts` шорты |
| `bottom` / `bottomDark` | `#93b3cf` / `#6d8fad` | низ / швы |
| `shoes` | `#6b4430` | |
| `height` / `build` | 1 / 1 | множители роста и ширины (ребёнок ≈ 0.85 роста) |
| `scale` | 0.8 | общий масштаб в мире сцены |

Стиль у всех персонажей один: мультяшный, большая голова. Точной копии лица не будет, узнаваемость даёт палитра, причёска, очки и одежда.

## Свой билдер (когда параметров мало: животное, робот, костюм)

`character.json` с полем `"module": "character.js"` вместо `builder`. Модуль экспортирует `createCharacter(params)` и возвращает:

```js
{ root, flip, body, J, scale: {x, y, z}, height, setMouth(v), setBlink(open) }
```

- `root` стоит между ступнями, смотрит в +z.
- `flip`: группа на высоте бёдер (y=1.0), вокруг неё сальто. В неё вложен `body` со смещением y=-1.0.
- `J`: суставы `spine, head, shL, shR, elL, elR, hipL, hipR, knL, knR`. Позы из rig.js крутят их rotation. Рука висит вдоль -y, правая сторона на -x. Если у существа нет рук, всё равно заведи пустые Object3D.
- Не ставь `root.scale` сам: движок умножает `scale` на сквош.
- Импорты только `three` и `./util.js` (а также `./rig.js`, `./kit.js`). Один `export` на переменную, без `export default`.

## 3D-модели (GLB) из фото

Пока не поддерживаются. План: персонаж с `"builder": "glb"`, модель со стандартным скелетом (Mixamo), сгенерированная сервисом «фото → 3D» и прошедшая авториг.
