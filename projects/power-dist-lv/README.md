[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# power-dist-lv

Вариант power-dist для слаботочных нагрузок: тот же вход 9–30 В + аккумулятор 4S LiFePO4,
та же логика и CAN FD, вместо buck-boost/сырых каналов — 4 выхода 3.3 или 5 В до 1 А
(выбор напряжения, включение, ток и напряжение каждого выхода — от MCU).

| Поле | Значение |
|---|---|
| Ревизия | A (схема + PCB) |
| Статус | схема и трассировка, плата не изготовлена; ERC 0 ошибок, BOM — позиции `TODO`/`unverified` ждут выбора и сверки (`hw bom`) |
| Генератор | `gen_schematic.py` (kisch) — `.kicad_sch` руками не править |
| Общие листы | `input`, `battery`, `mcu` строит `../power-dist/gen_schematic.py` (вход и АКБ — с параметрами `PATH_4A`): правка там попадает сюда при перегенерации |

```mermaid
flowchart LR
  VIN[VIN 9-30 V] --> EF0[TPS26630, 4 A] --> VSYS((VSYS))
  BAT[АКБ 4S] --> EF5[INA228 + TPS26630, 4 A] --> VSYS
  VSYS --> B1[OUTn: LMR33620 buck<br/>3.3 / 5 V] --> E1[TPS259621 eFuse<br/>1.2 A, clamp 3.8 / 5.7 V] --> J[клемма OUTn]
  VSYS --> BUCK[LMR36510 3V3] --> MCU[STM32G0B1]
  MCU -- SEL5, EN --> B1 & E1
  E1 -- ILM, VSNS, FLT --> MCU
  MCU <--> CAN[TCAN337G CAN FD]
```

| Документ | Содержание |
|---|---|
| `docs/requirements.md` | требования |
| `docs/architecture.md` | решения и риски |
| `docs/calculations.md` | расчёт номиналов канала |
| `docs/pinmap.md` | распиновка STM32 |
| `docs/open-questions.md` | открытые вопросы |
| `docs/erc-waivers.md` | принятые предупреждения ERC |
| `../power-dist/docs/` | вход, батарея, логика, CAN — общие с power-dist |

Проверка: `python3 gen_schematic.py && ../../hw check power-dist-lv`.
