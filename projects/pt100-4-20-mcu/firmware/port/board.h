#pragma once
/* PY32F002AF15P6 (TSSOP-20) pins. ../../verify.py checks this table against the netlist:
 * PIN_<net> must sit on net <net>. */
#include "py32f002ax5.h"

#define PIN_SCLK    GPIOB, 1
#define PIN_CS      GPIOB, 2
#define PIN_DIN     GPIOB, 0
#define PIN_DOUT    GPIOA, 7
#define PIN_DRDY    GPIOA, 4
#define PIN_PWM     GPIOA, 0        /* AF13 = TIM1_CH3 */
#define PIN_UART_RX GPIOF, 0        /* AF8 = USART1_RX */
#define PIN_UART_TX GPIOF, 1        /* AF8 = USART1_TX */

#define HCLK 8000000u
#define BAUD 9600u
