# Распиновка STM32G0B1CBT6 (LQFP48), power-dist-lv

Функции — из альтернатив символа KiCad `MCU_ST_STM32G0:STM32G0B1C_B-C-E_Tx`. Отличия от
`../power-dist/docs/pinmap.md` — только строки каналов; остальное (кварц, CAN, I2C, SWD,
вход, АКБ, LED) совпадает. Перед трассировкой — повторить в CubeMX.

| Вывод | Порт | Цепь | Функция |
|---|---|---|---|
| 11–14 | PA0–PA3 | CH1–CH4_IMON | ADC1_IN0–IN3 |
| 15–18 | PA4–PA7 | CH1–CH4_VSNS | ADC1_IN4–IN7 |
| 19–22 | PB0, PB1, PB2, PB10 | VIN_IMON, BAT_IMON, VIN_SNS, VSYS_SNS | ADC1_IN8–IN11 |
| 24–27 | PB12–PB15 | CH1–CH4_EN | GPIO out, высокий = выход вкл |
| 30, 31, 38, 39 | PC6, PC7, PD0, PD1 | CH1–CH4_SEL5 | GPIO out, высокий = 5 В |
| 23, 29, 32, 2 | PB11, PA9, PA10, PC14 | CH1–CH4_FLT | GPIO in, низкий = авария eFuse |
| 3 | PC15 | — | свободен |
