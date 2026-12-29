#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

uint32_t hal_ms(void);
void hal_idle(void);                                    /* sleep until the next interrupt */
void hal_spi(const uint8_t *tx, uint8_t *rx, int n);    /* one CS frame, SPI mode 1 */
bool hal_drdy(void);                                    /* true = conversion ready (pin low) */
void hal_pwm(uint16_t duty);                            /* duty / 65536 of VREF */
const void *hal_nv(int slot);                           /* slot 0..1, 128 bytes each */
bool hal_nv_write(int slot, const void *page128);       /* erase + program, page is 4-aligned */
void hal_tx(const char *s);
void hal_reset(void);
