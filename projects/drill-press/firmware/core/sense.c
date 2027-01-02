#include <math.h>
#include "press.h"

#define VREF 3.3f

float adc_ntc(uint16_t code)                       /* 10k to +3V3, NTC 10k B3950 to GND */
{
    if (code < 60 || code > 4000) return NAN;      /* shorted or open: outside about -25..160 degC */
    float r = (float)code / (ADC_FULL - (float)code);
    return 1.0f / (1.0f / 298.15f + logf(r) / 3950.0f) - 273.15f;
}

float adc_bus(uint16_t code) { return (float)code / ADC_FULL * VREF * 9.2f; }   /* 82k / 10k */
float adc_5v(uint16_t code) { return (float)code / ADC_FULL * VREF * 2.0f; }
float adc_depth(uint16_t code) { return (float)code / ADC_FULL * DEPTH_SPAN; }

float adc_ratio(uint16_t code, uint16_t code_5v) { return (float)code / (float)(code_5v > 1000 ? code_5v : 1000); }

float adc_current(uint16_t code, uint16_t code_5v, float zero)
{
    /* ACS712-30A: 66 mV/A at 5 V, ratiometric; divider 10k / 18k before the ADC, 10k / 10k for the 5 V rail */
    const float per_amp = 0.066f * (18.0f / 28.0f) / 2.5f;
    return (adc_ratio(code, code_5v) - zero) / per_amp;
}
