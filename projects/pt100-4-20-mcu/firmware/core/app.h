#pragma once
#include <stdint.h>
#include "nv.h"

#define F_OPEN 1u       /* sensor wire broken: input or reference out of range */
#define F_SHORT 2u      /* sensor shorted */
#define F_ADC 4u        /* no conversion, or registers corrupted */
#define F_CFG 8u        /* no valid stored configuration */
#define F_UNCAL 16u     /* not calibrated and not accepted */

typedef struct {
    float r, t, ma;     /* ohms, C, commanded mA */
    float tb, vref;     /* board temperature, reference voltage */
    uint32_t fault;
} app_state_t;

extern app_state_t app;

void app_init(void);
void app_poll(void);            /* call in a loop */
void app_line(char *s);         /* one UART command, without the line end */
