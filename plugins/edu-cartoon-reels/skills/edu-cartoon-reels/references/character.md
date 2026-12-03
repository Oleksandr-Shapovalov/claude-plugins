# Персонаж

Файл: `assets/engine/characters/teacher.js`. Настраивается из `scenario.character`, код трогать не нужно.

| Опция | По умолч. | Варианты |
|---|---|---|
| `type` | `teacher` | имя файла в `assets/engine/characters/` или `character.js` в проекте |
| `skin` | `#f6c5a3` | цвет кожи |
| `hair` / `hairDark` | `#e9b85a` / `#c9923a` | волосы и брови |
| `hairStyle` | `bob` | `bob` каре до подбородка, `long` ниже плеч, `bun` пучок |
| `iris` | `#22b0b5` | цвет глаз |
| `lip` | `#d6646a` | |
| `glasses` | `true` | круглые очки |
| `top` | `#6f4a3c` | цвет верха |
| `topStyle` | `halter` | `halter` открытые плечи, `tee` футболка |
| `bottom` / `bottomDark` | `#93b3cf` / `#6d8fad` | брюки и швы |
| `shoes` | `#6b4430` | |
| `scale` | `0.8` | рост в мире сцены (1 ≈ 2.3 единицы) |

## Подбор по фото

Смотри на фото и подбери: тон кожи, цвет и длину волос (`hairStyle`), очки, цвет глаз, цвет верха и низа. Пропорции и стиль у персонажа фиксированные (мультяшные, большая голова). Точной копии лица не будет, только узнаваемая палитра и детали.

Пример по `assets/characters/teacher-reference.png` (светлое каре, очки, коричневый топ, голубые джинсы):

```json
"character": { "hairStyle": "bob", "hair": "#e9b85a", "glasses": true, "top": "#6f4a3c", "topStyle": "halter", "bottom": "#93b3cf", "iris": "#22b0b5" }
```

## Свой тип персонажа

Нужен, если опций не хватает (борода, костюм, животное). Создай `character.js` в проекте (или новый файл в `assets/engine/characters/`) с тем же контрактом:

```js
import * as THREE from 'three';
import { V3, M, mat, limb } from './util.js';
export function createCharacter(opts) {
  // ...
  return { root, flip, body, J, head, scale, height, setMouth(v) {}, setBlink(open) {} };
}
```

- `root`: точка между ступнями, персонаж смотрит в +z.
- `flip`: группа на высоте бёдер (y=1.0 в масштабе 1), вокруг неё делается сальто. `body` вложен в `flip` со смещением y=-1.0.
- `J`: суставы `spine, head, shL, shR, elL, elR, hipL, hipR, knL, knR` (Object3D). Позы из `rig.js` крутят их rotation. Рука висит вдоль -y, правая сторона персонажа на -x.
- `setMouth(0..1)` открывает рот, вызывается каждый кадр по огибающей голоса. `setBlink(0..1)` моргание.
- Не ставь `root.scale` сам: движок умножает `scale` на сквош при прыжках.

Правила импорта для сборщика: только `import * as THREE from 'three'` и `import { ... } from './util.js'` (а также './rig.js', './safe-zones.js'); один `export` на одну переменную; без `export default`.
