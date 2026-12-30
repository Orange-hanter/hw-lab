# Реестр плат

## В этом репозитории

| Плата | Статус | Описание |
|---|---|---|
| `example-led` | пример | генерация схемы кодом через `tools/kisch` |
| `power-dist` | rev A, схема | распределение питания: VIN 9–30 В + АКБ 4S LFP, 2 выхода 3.3–24 В (buck-boost) + 2 на eFuse, мониторинг и управление по CAN FD |
| `power-dist-lv` | rev A, схема | вариант power-dist для слаботочных нагрузок: 4 выхода 3.3/5 В до 1 А (buck + eFuse), общие вход/АКБ/логика |
| `pt100-4-20` | rev A, схема + PCB | Pt100 (3 провода, −50…+150 °C) → 4–20 мА от петли 24 В на XTR105, 54×34 мм, 2 слоя |
| `pt100-4-20-head` | rev A, схема + PCB | pt100-4-20 для головки датчика формы B: Ø44 мм, 2 × M4 через 33 мм, двухступенчатая защита |
| `pt100-4-20-mcu` | rev A, схема + PCB + прошивка | тот же форм-фактор Ø44 мм, 4 слоя: ADS1220 + PY32F002A + XTR115, калибровка по UART, ток аварии при отказе датчика или АЦП |
| `robodog-joint` | rev A, схема | привод робособаки: FOC 3S 18 А, AT32M412 + DRV8300, MT6701, CAN |

## Проекты больше одной платы

| Проект | Статус | Описание |
|---|---|---|
| `robodog` | CAD + симуляция + ядра прошивок | робособака 3,2 кг, 8 своих приводов: `params.py`, `mech/`, `sim/`, `firmware/`, смета ≤ $300 |

## В других репозиториях

Не перенесены, чтобы не ломать историю и связи с прошивкой. `./hw check <путь>` работает
с ними напрямую (проверка BOM потребует полей MPN).

| Плата | Путь | Состояние |
|---|---|---|
| DI-8CH (Arduino Nano, Modbus RTU) | `~/Git/_my/gateway-swarm-go/hardware/di-module-8ch/kicad` | схема + PCB, генератор kisch |
| DI-8CH STM32 (Ethernet + RS485) | `~/Git/_my/gateway-swarm-go/hardware/di-module-8ch/kicad-stm32` | многолистовая схема, генератор kisch |
| Controller board rev A (PLC test stand) | `~/Git/_my/plc-cabinet-otk-test-stand/hardware/controller-board-rev-a` | требования, pin map, чек-лист; KiCad-проект пустой |
| 4-20 mA sensor node / gateway / loop simulator | `~/Git/_my/embedded-4-20ma-radio-lab/hardware` | требования и архитектура; KiCad-проекты пустые |
