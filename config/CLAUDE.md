# Интеграции по проектам

Плагины Vercel и Figma глобально выключены, чтобы не занимать контекст. Если пользователь просит подключить их в проекте («подключи Vercel», «здесь нужна Figma»):

1. В корне проекта создай или дополни `.claude/settings.local.json`, ключ `enabledPlugins`:
   - Vercel: `"vercel@claude-plugins-official": true`
   - Figma: `"figma@synced": true` (плагин сам поднимает MCP-сервер Figma и скиллы)
2. Если это git-репозиторий, добавь `.claude/settings.local.json` в `.git/info/exclude`, если его там ещё нет.
3. Скажи пользователю выполнить `/reload-plugins`. При первом использовании MCP нужно один раз войти через `/mcp`.

Чтобы отключить, поставь `false` или удали ключ, затем снова `/reload-plugins`. Глобальные настройки в `~/.claude/settings.json` не трогай.
