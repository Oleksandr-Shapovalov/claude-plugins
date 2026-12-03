# Личные плагины для Claude Code

Маркетплейс `shapovalov-plugins`: мои плагины и скиллы плюс бэкап глобальных настроек Claude Code.

| Плагин | Что внутри |
|---|---|
| `video-studio` | Монтаж говорящих роликов: `video-edit`, `video-cut`, `video-audio`, `video-look`, `video-zoom`, `video-captions`, `video-export`, `video-cover`, `video-cleanup` |
| `reels-studio` | 3D-мультики на three.js: `reels-core`, `reels-character`, `reels-theme`, `reels-scene`, `teacher-explainer` |
| `edu-cartoon-reels` | Первая версия мультиков «учитель объясняет» (предшественник reels-studio) |
| `reels-writing` | `reels-audience-map`, `reels-content-plan`, `reels-script-decode`, `reels-script-write`, `reels-script-review`, `threads-post-write` |

## Установка на новом компьютере

```bash
git clone https://github.com/Oleksandr-Shapovalov/claude-plugins.git ~/projects/own/claude-plugins
```
В Claude Code:
```
/plugin marketplace add ~/projects/own/claude-plugins
/plugin install video-studio@shapovalov-plugins
```
Локальная папка как источник — правки в скиллах работают сразу, без переустановки. Без клона можно подключить и прямо с GitHub: `/plugin marketplace add Oleksandr-Shapovalov/claude-plugins`.

Окружения (venv, модели) в git не хранятся, их создают скрипты плагинов:
- video-studio: `bash plugins/video-studio/bin/setup.sh` → `~/.local/share/video-studio/venv`
- reels-studio: `bash plugins/reels-studio/skills/reels-core/scripts/setup.sh` → `~/.reels-studio/.venv`
- edu-cartoon-reels: `bash plugins/edu-cartoon-reels/skills/edu-cartoon-reels/scripts/setup.sh` → `.venv` внутри скилла

## config/ — бэкап глобальных настроек

`config/CLAUDE.md`, `config/settings.json`, `config/agents/` — копии из `~/.claude/`. Восстановление: скопировать обратно в `~/.claude/`. Обновить бэкап: `bash config/sync.sh`.

Чужие плагины и скиллы здесь не хранятся — они ставятся из своих источников:
- frontend-slides — маркетплейс `https://github.com/zarazhangrui/frontend-slides.git` (прописан в settings.json);
- vercel, figma — официальный маркетплейс, включаются по проектам (см. config/CLAUDE.md);
- impeccable (скилл в `~/.claude/skills/impeccable` + агенты `impeccable-*` + хуки в settings.json) — ставится его собственным установщиком;
- скиллы из claude.ai (docs, pdf, grill-me, Matt Pocock и т.п.) синхронизируются из аккаунта автоматически.
