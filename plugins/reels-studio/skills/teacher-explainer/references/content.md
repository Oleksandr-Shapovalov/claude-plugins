# content для teacher-explainer

```json
"format": "teacher-explainer",
"cast": { "teacher": "teacher-olena" },
"content": {
  "teacher": "teacher",
  "topic": "БУДОВА КЛІТИНИ",
  "title": { "kicker": "БІОЛОГІЯ ПРОСТО", "line1": "Що всередині", "line2": "клітини?" },
  "intro": { "voice": "Що всередині клітини? Погнали!", "hello": "Привіт!", "duration": 2.6 },
  "minHold": 5,
  "stops": [
    { "point": "membrane", "title": "Мембрана", "text": "Це шкіра клітини...", "voice": "Мембрана. Це шкіра клітини...", "color": "#ff4f86" },
    { "point": "nucleus", "title": "Ядро", "trick": "flip", "text": "...", "voice": "...", "timing": { "speed": 0.7 } }
  ],
  "outro": { "point": "nucleus", "trick": "flip", "title": ["Клітина: ціле місто", "всередині тебе!"], "sub": "Біологія = весело!", "voice": "Клітина: ціле місто всередині тебе!" }
}
```

| Поле | |
|---|---|
| `teacher` | роль из cast (по умолчанию первая) |
| `topic` | плашка сверху, КАПСОМ, до ~22 символов |
| `title` | заголовок вступления: `kicker` маленький, `line1`, `line2` крупный цветной |
| `intro.voice` | первая фраза под заголовок (звучит, пока учитель падает) |
| `intro.hello` | облачко над головой, пусто = нет |
| `minHold` | минимальная длина остановки, с (по умолчанию 5) |
| `stops[].point` | точка сцены |
| `stops[].title` / `sub` / `text` | карточка |
| `stops[].voice` | что произносится, режется по нему |
| `stops[].color` | цвет карточки, иначе `theme.palette[i]` |
| `stops[].trick` | `none` \| `flip` \| `twist` |
| `stops[].timing` | тайминг этой остановки (`speed`, `jumpTime`, `jumpHeight`, `pad`…) |
| `outro` | `point`, `trick`, `title` (строка или строки), `sub`, `voice` |

Готовый пример целиком: `../assets/cell.project.json`.
