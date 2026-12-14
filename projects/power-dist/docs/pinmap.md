# Распиновка STM32G0B1CBT6 (LQFP48)

Функции выводов взяты из альтернатив символа KiCad `MCU_ST_STM32G0:STM32G0B1C_B-C-E_Tx`
(генерируется из базы STM32CubeMX). Перед трассировкой — повторить в CubeMX (конфликты таймеров/DMA).

| Вывод | Порт | Цепь | Функция |
|---|---|---|---|
| 8 / 9 | PF0 / PF1 | кварц 8 МГц | RCC_OSC_IN / RCC_OSC_OUT |
| 11 | PA0 | CH3_IMON | ADC1_IN0 |
| 12 | PA1 | CH4_IMON | ADC1_IN1 |
| 13 | PA2 | CH3_VSNS | ADC1_IN2 |
| 14 | PA3 | CH4_VSNS | ADC1_IN3 |
| 15 | PA4 | CH1_VSET | DAC1_OUT1 |
| 16 | PA5 | CH2_VSET | DAC1_OUT2 |
| 17 | PA6 | CH1_VSNS | ADC1_IN6 |
| 18 | PA7 | CH2_VSNS | ADC1_IN7 |
| 19 | PB0 | VIN_IMON | ADC1_IN8 |
| 20 | PB1 | BAT_IMON | ADC1_IN9 |
| 21 | PB2 | VIN_SNS | ADC1_IN10 |
| 22 | PB10 | VSYS_SNS | ADC1_IN11 |
| 23 | PB11 | REG_ALERT | GPIO in / EXTI, низкий = тревога INA228 CH1/CH2 |
| 24 / 25 | PB12 / PB13 | CH1_EN / CH2_EN | GPIO out, высокий = преобразователь вкл |
| 26 / 27 | PB14 / PB15 | CH3_SHDN / CH4_SHDN | GPIO out, высокий = канал вкл |
| 28 | PA8 | CHG_EN | GPIO out |
| 30 / 31 | PC6 / PC7 | CH1_PG / CH2_PG | GPIO in, высокий = VOUT в окне −9/+10 % |
| 38 / 39 | PD0 / PD1 | CH3_FLT / CH4_FLT | GPIO in, низкий = авария |
| 40 / 41 | PD2 / PD3 | VIN_FLT / BAT_FLT | GPIO in |
| 42 | PB3 | VIN_PG | GPIO in |
| 43 | PB4 | BAT_ALERT | GPIO in / EXTI |
| 44 | PB5 | BAT_OFF | GPIO out |
| 45 / 46 | PB6 / PB7 | I2C_SCL / I2C_SDA | I2C1 |
| 47 / 48 | PB8 / PB9 | CAN RXD / TXD | FDCAN1_RX / FDCAN1_TX |
| 33 | PA11 | CAN S (silent) | GPIO out |
| 34 | PA12 | CAN FAULT | GPIO in |
| 35 / 36 | PA13 / PA14 | SWDIO / SWCLK | SWD (PA14 общий с BOOT0) |
| 10 | PF2 | NRST | |
| 1 | PC13 | LED RUN | |
| 37 | PA15 | LED FAULT | |
| 2, 3, 29, 32 | PC14, PC15, PA9, PA10 | — | свободны (PA9/PA10 — выводы UCPD dead battery) |

Выводы 33/34 в символе подписаны `PA9/PA11`, `PA10/PA12`: по умолчанию это PA11/PA12,
переназначение на PA9/PA10 делается битом SYSCFG и здесь не используется.
