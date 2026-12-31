# Библиотека hw-lab

Порядок поиска компонента: стандартные библиотеки KiCad → `hw-lab` → новый символ/футпринт в `hw-lab`.

| Файл | Содержимое |
|---|---|
| `hw-lab.kicad_sym` | собственные символы (то, чего нет в стандартных библиотеках KiCad) |
| `hw-lab.pretty/` | собственные футпринты, один `.kicad_mod` на корпус |
| `hw-lab.pretty/*_LIAN_*` | логотип и знак для шелкографии, делает `tools/brand/build.py`, правила — [`assets/brand`](../assets/brand/README.md) |
| `3dmodels/` | STEP-модели; путь в футпринте: `${KIPRJMOD}/../../lib/3dmodels/<file>.step` |
| `parts.csv` | база компонентов, ключ — `mpn` |

Подключение: в каждом проекте `sym-lib-table`/`fp-lib-table` ссылаются на
`${KIPRJMOD}/../../lib/...` — работает без настройки переменных окружения.
Плата вне `projects/` должна определить путь сама.

## parts.csv

`status`: `active` | `nrnd` | `eol` | `unverified`. `hw bom --strict` пропускает только `active`.
Поле `footprint` сверяется с футпринтом символа на схеме.

## Правила для новых символов и футпринтов

- Следовать KiCad Library Convention (KLC): pin 1 / origin, courtyard, слой Fab с `${REFERENCE}`.
- Футпринт — по land pattern из datasheet (IPC-7351), источник размеров — в описании футпринта.
- Импорт из SnapEDA / Ultra Librarian / easyeda2kicad допускается, но футпринт проверяется
  по datasheet перед использованием; в `notes` записать источник.
