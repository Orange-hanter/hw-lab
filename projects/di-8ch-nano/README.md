[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# di-8ch-nano

<img src="docs/card.jpg" alt="di-8ch-nano, рендер платы" width="560">

Модуль на 8 дискретных входов 24 В на Arduino Nano v3. Опрос по Modbus RTU через USB-UART платы Nano.

| Поле | Значение |
|---|---|
| Ревизия | A, не развивается: заменена модулем [`../di-8ch-din/`](../di-8ch-din/) |
| Статус | схема, плата и прошивка; на железе не проверялись — [`docs/open-questions.md`](docs/open-questions.md) |
| Плата | 92 × 68 мм, 2 слоя, 7 мм между полем и логикой |
| МК | Arduino Nano v3 (ATmega328P, 16 МГц) |
| Канал | общий с [`../di-8ch-stm32/`](../di-8ch-stm32/), подтяжка к 5 В; [расчёт](../di-8ch-stm32/docs/calculations.md) |
| Прошивка | [`firmware/di_modbus.asm`](firmware/di_modbus.asm), AVR-ассемблер, антидребезг 20 мс |
| Карта Modbus | [`../di-8ch-stm32/docs/modbus-map.md`](../di-8ch-stm32/docs/modbus-map.md) |

| Сигнал | Nano | ATmega328P |
|---|---|---|
| DI1…DI6 | D2…D7 | PD2…PD7 |
| DI7, DI8 | D8, D9 | PB0, PB1 |
| ACT | D13 | PB5 |

```sh
python3 gen_schematic.py && python3 verify.py     # схема и сверка с распиновкой прошивки
../../hw pcb di-8ch-nano
../../hw route di-8ch-nano --pour /COM_F:0-27.6,GND:35-68 --stitch 4 --passes 6
../../hw check di-8ch-nano
make -C firmware                                  # нужен avra
make -C firmware test                             # запросы Modbus на модели ATmega328P
make -C firmware flash PORT=/dev/ttyUSB0          # нужен avrdude
```

На рендере нет самого Nano: в библиотеке KiCad нет его 3D-модели. USB смотрит в левый край.

USB не развязан от логики. Поле развязано оптопарами: `COM_F` с `GND` платы не соединять.
