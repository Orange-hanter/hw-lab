/* Foot sensor: a shutter on the spring cap covers a slotted photo sensor. Only on the knee boards.
 * The port switches the LED at 1 kHz and calls foot_sample() with the two ADC readings, LED on and LED off. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define FOOT_HZ     1000

typedef struct {
    float level;                /* share of the supply at no load, 0 = this board has no foot */
    float free;                 /* the same, follows dirt and temperature */
    float travel;               /* mm, filtered */
    bool ok;
    uint8_t count;              /* samples that disagree with ok */
} foot_t;

void foot_init(foot_t *f, float level);
void foot_sample(foot_t *f, float lit, float dark);     /* ADC readings, 0..1 of the supply */
uint8_t foot_code(const foot_t *f);                     /* for the CAN reply: 0 = not known, 1..63 = 0..FOOT_TRAVEL */
