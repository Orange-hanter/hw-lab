/* Field-oriented current control, pure functions. Amplitude-invariant transforms: iq is the peak
 * phase current, torque = 1.5 * pole pairs * flux * iq. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct { float d, q; } dq_t;

typedef struct {
    float kp, ki;               /* V/A, V/(A*s) */
    float int_d, int_q;         /* V */
} cc_t;

/* gains for a closed-loop bandwidth of bw rad/s with zero-pole cancellation */
void cc_tune(cc_t *c, float r, float l, float bw);
/* one step; feed-forward of the rotational voltage; the output stays inside |v| <= v_max */
dq_t cc_step(cc_t *c, dq_t ref, dq_t i, float we, float l, float flux, float v_max, float dt);

dq_t park(float ia, float ib, float ic, float s, float c);
/* centred (min-max) modulation; duty 0..1 for the high-side switches */
void svm(dq_t v, float s, float c, float vbat, float duty[3]);

/* MT6701 SSI frame, 24 bits: angle 14, status 4, CRC 6. False on a CRC or magnetic field error. */
bool mt6701_decode(uint32_t frame, uint16_t *angle);
uint8_t mt6701_crc(uint32_t data18);
