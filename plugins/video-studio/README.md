# video-studio

Локальный монтаж говорящих вертикальных роликов поверх Claude Code. Без облака, ключей и подписок: mlx-whisper (Apple Silicon), ffmpeg, headless Chrome.

| Скилл | Что делает |
|---|---|
| `video-edit` | Весь монтаж по шагам и правила стиля |
| `video-cut` | Дубли, запинки, паузы и вдохи по расшифровке + проверка результата |
| `video-audio` | Шумоподавление, компрессия, музыка, −14 LUFS |
| `video-look` | Пресеты цвета с ползунками CapCut, LUT, шумоподавление, резкость, галерея выбора |
| `video-zoom` | Зумы (наезды) на акцентах: плавные или резкие |
| `video-captions` | Динамические субтитры с пресетами (украинский) |
| `video-export` | Финальный файл под Reels / TikTok / Shorts + чек-лист загрузки |
| `video-cover` | Обложка: лучший кадр с лицом + заголовок, проверка сетки 3:4 |
| `video-cleanup` | Удаление промежуточных файлов после экспорта |

## Установка

```bash
brew install ffmpeg uv
bash plugins/video-studio/bin/setup.sh   # venv в ~/.local/share/video-studio, модель Whisper ~1.6 ГБ
```
В Claude Code:
```
/plugin marketplace add ~/projects/own/video-studio
/plugin install video-studio@video-studio
```
После правок в исходниках: `/plugin marketplace update video-studio`, затем переустановить плагин.

## Структура

```
bin/setup.sh          общее окружение (venv вне плагина — переживает обновления)
lib/vstudio/          общий код: ffprobe/ffmpeg, распознавание
skills/<скилл>/       SKILL.md + scripts/
```
Новый шаг пайплайна = новый скилл со своим скриптом; общий код — в `lib/vstudio`, скрипты подключают его через `sys.path` (`parents[3] / "lib"`).
