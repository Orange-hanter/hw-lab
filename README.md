# hw-lab

Монорепо для разработки печатных плат и электронных устройств в KiCad 10:
проекты плат, общая библиотека компонентов, шаблон, скрипты проверки и выпуска,
инструменты для работы с ИИ.

## Структура

| Путь | Что там |
|---|---|
| `projects/<board>/` | KiCad-проекты плат (`.kicad_pro/.kicad_sch/.kicad_pcb`, `docs/`, `build/` — генерируется) |
| `projects/INDEX.md` | реестр плат, включая живущие в других репозиториях |
| `lib/hw-lab.kicad_sym`, `lib/hw-lab.pretty/`, `lib/3dmodels/` | собственные символы, футпринты, 3D |
| `lib/parts.csv` | база компонентов: MPN → производитель, футпринт, символ, LCSC, статус |
| `templates/board/` | шаблон новой платы: правила DRC, текстовые переменные `BOARD/REV/AUTHOR`, подключённые библиотеки |
| `tools/hw.py` (`./hw`) | CLI: new, erc, drc, bom, check, export, ai-pack |
| `tools/kisch/` | генератор схем из Python: координаты выводов из библиотек KiCad, провод не может промахнуться мимо вывода |
| `ai/` | процесс работы с ИИ, промпты ревью, чек-листы, варианты KiCad MCP |
| `docs/conventions.md` | имена цепей, позиционные обозначения, поля символов, ревизии |

## Быстрый старт

```bash
./hw new my-board            # projects/my-board из шаблона, свежие UUID
open projects/my-board/my-board.kicad_pro
./hw check my-board          # ERC + DRC (с паритетом схема↔плата) + BOM против lib/parts.csv
./hw ai-pack my-board        # build/ai-pack.md: требования, компоненты, цепи по выводам, ERC/DRC — для ревью ИИ
./hw export my-board         # build/fab-revA/: PDF схемы, netlist, BOM, gerbers+drill zip, pos, STEP
```

Нужен только `kicad-cli` (KiCad 10) и python3 ≥ 3.10, сторонних пакетов нет.
Путь к `kicad-cli`: переменная `KICAD_CLI`, иначе `PATH`, иначе бандл в `/Applications/KiCad`.

## Два способа рисовать схему

| Способ | Когда |
|---|---|
| Руками в Eeschema | обычная схемотехника, аналог, нестандартная графика |
| Кодом через `tools/kisch` | повторяющиеся каналы, платы которые генерирует ИИ-агент; агент правит `gen_schematic.py`, а не `.kicad_sch` |

Пример второго способа: `projects/example-led/gen_schematic.py` (вход 24 В → PTC →
защита от переполюсовки → светодиод). В первой версии примера диод D1 был
развёрнут; ERC это не ловит (выводы passive), ошибку показал раздел Nets в `ai-pack.md`.

## Процесс

`ai/workflow.md`: требования → архитектура → выбор компонентов → схема → `hw check` →
ревью по `ai-pack` → трассировка → `hw check` → `hw export` → bring-up.

## Что ИИ не решает

Выбор компонентов по наличию и жизненному циклу, clearance/creepage и
сертификация, RF-согласование, surge/ESD, тепловой расчёт, финальная трассировка —
ИИ готовит вопросы и проверки, решение подтверждается datasheet, расчётом, измерением.
