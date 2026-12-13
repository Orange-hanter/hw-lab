# KiCad MCP-серверы (не подключены)

Дают агенту прямые операции над проектом KiCad (размещение, трассировка, ERC/DRC, экспорт).
В репозитории не включены: `hw` + `kisch` покрывают проверку и генерацию схем без
стороннего кода. Подключать — решение владельца.

| Проект | Что заявлено | Лицензия |
|---|---|---|
| [mixelpixx/KiCAD-MCP-Server](https://github.com/mixelpixx/KiCAD-MCP-Server) | ~122 инструмента: схема, PCB, ERC/DRC, экспорт | MIT; новая разработка ушла в Konnect |
| [mixelpixx/konnect](https://github.com/mixelpixx/konnect) | нативный плагин KiCad 10 на Rust, ~228 инструментов, бета | AGPL-3.0 |
| [kicad-mcp-pro](https://pypi.org/project/kicad-mcp-pro/) | профили инструментов, матрица функций KiCad 10 | MIT |
| [mcp-server-kicad](https://pypi.org/project/mcp-server-kicad/) | отдельные серверы для схемы/PCB/символов/футпринтов, плагин Claude Code | см. PyPI |

Возможности взяты из README проектов и не проверены. Перед подключением: свежесть
коммитов, поддержка KiCad 10.0.x, какие операции пишут в файлы (делать на ветке).

Подключение на уровне проекта (пример для пакета с PyPI):

```bash
claude mcp add --scope project kicad -- uvx kicad-mcp-pro
```
