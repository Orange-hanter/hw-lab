#pragma once
#include <stdbool.h>
#include <stdint.h>

/* SBAS501D. Sensor wiring: J2.2 -> AIN0 (sense), AIN2 (IDAC); J2.1 -> AIN1 (sense), AIN3 (IDAC);
 * J2.3 -> REFP0 and the reference resistor. */
typedef enum {
    ADC_RTD_A,          /* IDAC1 -> J2.2, IDAC2 -> J2.1 */
    ADC_RTD_B,          /* swapped: the mean of A and B does not depend on IDAC mismatch */
    ADC_VREF,           /* (REFP0 - REFN0) / 4 against the internal 2.048 V */
    ADC_TEMP,           /* on-chip temperature sensor */
} adc_ch_t;

#define ADC_GAIN 16
#define ADC_FS 8388608.0f

void ads_reset(void);
void ads_start(adc_ch_t ch);
/* Reads the result and the registers back; false = registers differ from what was written. */
bool ads_read(adc_ch_t ch, int32_t *code);
