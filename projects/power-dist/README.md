[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# power-dist

Модуль распределения питания: вход 9–30 В + аккумулятор 4S, общая шина VSYS,
2 регулируемых выхода 3.3–24 В (buck-boost) и 2 выхода VSYS на eFuse, измерение тока и напряжения
каждого канала, управление и диагностика по CAN FD.

| Поле | Значение |
|---|---|
| Ревизия | A (схема, без трассировки) |
| Статус | черновик схемы: ERC 0 ошибок, BOM — позиции `TODO`/`unverified` ждут выбора и сверки (`hw bom`) |
| Генератор | `gen_schematic.py` (kisch) — `.kicad_sch` руками не править |
| Зависимые платы | `power-dist-lv` импортирует отсюда `build_input`, `build_battery`, `build_mcu`: после их правки перегенерировать и проверить обе платы |

```mermaid
flowchart LR
  VIN[VIN 9-30 V] --> F1[F 10A + TVS SMCJ36CA] --> EF0[TPS26630 + Q blocking<br/>UV 8.5 / OV 33 V, 6 A]
  BAT[АКБ 4S] --> F2[F 10A + TVS] --> SH[шунт 5 мОм<br/>INA228] --> EF5[TPS26630 + Q blocking<br/>UV 10.1 V, 6 A]
  EF0 --> VSYS((VSYS))
  EF5 --> VSYS
  VSYS --> BB1[OUT1 LM5176 buck-boost<br/>3.3-24 V, 2 A, INA228] & BB2[OUT2 то же]
  VSYS --> CH3[OUT3 eFuse 2 A] & CH4[OUT4 eFuse 2 A]
  VSYS --> BUCK[LMR36510 3V3] --> MCU[STM32G0B1]
  MCU -- DAC VSET, EN --> BB1 & BB2
  MCU <--> CAN[TCAN337G CAN FD]
  EF0 -- VIN_PG --> PRI[VIN priority:<br/>батарея off]
  PRI --> EF5
  VIN -.-> CHG[порт зарядного модуля] -.-> BAT
```

| Документ | Содержание |
|---|---|
| `docs/requirements.md` | требования и принятые допущения |
| `docs/architecture.md` | решения и почему, режимы работы, риски |
| `docs/calculations.md` | расчёт всех номиналов со ссылками на datasheet |
| `docs/pinmap.md` | распиновка MCU |
| `docs/can-map.md` | сообщения CAN: телеметрия и команды |
| `docs/erc-waivers.md` | принятые предупреждения ERC |
| `docs/open-questions.md` | что решить до трассировки |

```bash
python3 gen_schematic.py        # пересобрать схему
../../hw check power-dist       # ERC + BOM
../../hw ai-pack power-dist     # текстовый вид для ревью
```

## Ограничение генератора

Связность задана метками и проверена по netlist (`build/ai-pack.md`), но расстановка
символов грубая: метки местами перекрываются. Когда схема стабилизируется, её «замораживают»:
последний раз генерируют, дальше правят в Eeschema, а `gen_schematic.py` переносят в `docs/` как историю.
