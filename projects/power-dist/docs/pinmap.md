# Распиновка STM32G0B1CBT6 (LQFP48)

ADC-каналы и альтернативные функции взяты по памяти и **не сверены** с DS/CubeMX — TODO verify
до трассировки (строка STM32G0B1CBT6 в `lib/parts.csv` имеет статус `unverified`).

| Вывод | Порт | Цепь | Функция |
|---|---|---|---|
| 11 | PA0 | CH1_IMON | ADC1_IN0 |
| 12 | PA1 | CH2_IMON | ADC1_IN1 |
| 13 | PA2 | CH3_IMON | ADC1_IN2 |
| 14 | PA3 | CH4_IMON | ADC1_IN3 |
| 15 | PA4 | CH1_VSNS | ADC1_IN4 |
| 16 | PA5 | CH2_VSNS | ADC1_IN5 |
| 17 | PA6 | CH3_VSNS | ADC1_IN6 |
| 18 | PA7 | CH4_VSNS | ADC1_IN7 |
| 19 | PB0 | VIN_IMON | ADC1_IN8 |
| 20 | PB1 | BAT_IMON | ADC1_IN9 |
| 21 | PB2 | VIN_SNS | ADC1_IN10 |
| 22 | PB10 | VSYS_SNS | ADC1_IN11 (TODO verify) |
| 24–27 | PB12–PB15 | CH1..4_SHDN | GPIO out, высокий = канал вкл |
| 30, 31, 38, 39 | PC6, PC7, PD0, PD1 | CH1..4_FLT | GPIO in, низкий = авария |
| 40 | PD2 | VIN_FLT | GPIO in |
| 41 | PD3 | BAT_FLT | GPIO in |
| 42 | PB3 | VIN_PG | GPIO in, высокий = VIN в норме |
| 43 | PB4 | BAT_ALERT | GPIO in / EXTI (INA228) |
| 44 | PB5 | BAT_OFF | GPIO out, высокий = батарея отключена |
| 28 | PA8 | CHG_EN | GPIO out, высокий = заряд разрешён |
| 45 / 46 | PB6 / PB7 | RS-485 DI / RO | USART1_TX / RX (AF0) |
| 34 | PA12 | RS-485 DE, /RE | USART1_DE (AF1) |
| 47 / 48 | PB8 / PB9 | I2C_SCL / SDA | I2C1 (AF6) |
| 35 / 36 | PA13 / PA14 | SWDIO / SWCLK | SWD (PA14 общий с BOOT0) |
| 10 | PF2 | NRST | |
| 1 | PC13 | LED RUN | |
| 37 | PA15 | LED FAULT | |
| 2, 3, 8, 9, 23, 29, 32, 33 | PC14, PC15, PF0, PF1, PB11, PA9, PA10, PA11 | — | свободны (на rev B: USB на PA11/PA12 потребует переноса DE) |
