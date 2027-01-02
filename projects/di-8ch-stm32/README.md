[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# di-8ch-stm32

<img src="docs/card.jpg" alt="di-8ch-stm32, рендер платы" width="560">

Модуль на 8 дискретных входов 24 В с гальванической развязкой. Состояние входов отдаётся по Modbus TCP
(Ethernet, W5500) и Modbus RTU (RS-485).

| Поле | Значение |
|---|---|
| Ревизия | A |
| Статус | схема и плата, не изготавливалась — [`docs/open-questions.md`](docs/open-questions.md) |
| Входы | IEC 61131-2, тип 1; порог 8.9–11.3 В по расчёту |
| Плата | 92 × 88 мм, 4 слоя, 7 мм между полем и логикой |
| МК | STM32F103C8T6, SWD |
| Прошивка | не написана |
| Вариант | [`../di-8ch-nano/`](../di-8ch-nano/) — те же входы на Arduino Nano, Modbus RTU через USB; заменена на [`../di-8ch-din/`](../di-8ch-din/) |

```mermaid
flowchart LR
  F[поле 24 В<br/>8 входов + COM_F] --> CH["8 x канал<br/>TVS, 3 кОм, стабилитрон, LTV-817S"]
  CH -. изоляция .-> MCU[STM32F103C8T6]
  V[24 В логики] --> B[LMR36510, 3.3 В] --> MCU
  MCU -- SPI --> W[W5500] --> RJ[RJ45, Modbus TCP]
  MCU -- USART1 --> R[THVD1450] --> T[RS-485, Modbus RTU]
  MCU --> LED[8 x канал, STATUS, FAULT]
```

| Лист | Содержимое |
|---|---|
| `di-8ch-stm32.kicad_sch` | корень: полевой клеммник J1, 8 листов канала |
| `di_channel.kicad_sch` | канал, повторяется 8 раз (обозначения 101…, 201…, …) |
| `power.kicad_sch` | 24 В → PTC, диод, TVS → 3.3 В |
| `mcu.kicad_sch`, `ethernet.kicad_sch`, `rs485.kicad_sch`, `indication.kicad_sch` | МК, W5500 + RJ45, RS-485, светодиоды |

| Документ | Содержание |
|---|---|
| [`docs/requirements.md`](docs/requirements.md) | требования |
| [`docs/calculations.md`](docs/calculations.md) | расчёт канала, питание, изоляция |
| [`docs/pinmap.md`](docs/pinmap.md) | распиновка STM32 |
| [`docs/modbus-map.md`](docs/modbus-map.md) | карта Modbus, общая для обеих плат |
| [`docs/next-rev.md`](docs/next-rev.md) | варианты канала и архитектура следующей ревизии |
| [`docs/open-questions.md`](docs/open-questions.md) | что проверить на первой плате, что исправлено |
| [`docs/fab.md`](docs/fab.md) | параметры заказа и сборка |

```sh
python3 gen_schematic.py && python3 verify.py     # схема и сверка netlist с замыслом
../../hw pcb di-8ch-stm32                         # расстановка, полигоны, изоляционная полоса
../../hw route di-8ch-stm32 --pour /COM_F:0-27.6,GND:35-88 --stitch 4 --passes 12
../../hw check di-8ch-stm32
```

Freerouting от запуска к запуску даёт разную трассировку и может оставить цепь неразведённой: после `route` обязателен `check`.

`verify.py` ловит то, что пропускает ERC: полярность диодов, закороченные детали, провод поверх вывода, канал → вывод МК,
связь `COM_F` с `GND`. Зазор поле ↔ логика проверяет DRC по правилу из `di-8ch-stm32.kicad_dru`.
Канал общий с `di-8ch-nano`: `build_channel()` в `gen_schematic.py`, `field_side()` в `gen_pcb.py`.

На рендере нет RJ45: у HR911105A нет 3D-модели в библиотеке KiCad.

J1 открыт к верхнему краю, поэтому канал 1 на рисунке справа. Питание, RS-485 и Ethernet — на нижнем крае.
