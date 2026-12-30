#include "foc.h"

#include <math.h>

#define SQRT3_2 0.8660254f

void cc_tune(cc_t *c, float r, float l, float bw)
{
    c->kp = l * bw;
    c->ki = r * bw;
    c->int_d = c->int_q = 0.0f;
}

dq_t cc_step(cc_t *c, dq_t ref, dq_t i, float we, float l, float flux, float v_max, float dt)
{
    float ed = ref.d - i.d, eq = ref.q - i.q;
    float nd = c->int_d + c->ki * ed * dt, nq = c->int_q + c->ki * eq * dt;
    dq_t v = {c->kp * ed + nd - we * l * i.q, c->kp * eq + nq + we * (l * i.d + flux)};
    float mag = sqrtf(v.d * v.d + v.q * v.q);
    if (mag > v_max) {
        float k = v_max / mag;
        v.d *= k;
        v.q *= k;
        /* saturated: let the integrators move only towards zero */
        if (fabsf(nd) < fabsf(c->int_d))
            c->int_d = nd;
        if (fabsf(nq) < fabsf(c->int_q))
            c->int_q = nq;
        return v;
    }
    c->int_d = nd;
    c->int_q = nq;
    return v;
}

dq_t park(float ia, float ib, float ic, float s, float c)
{
    float al = (2.0f * ia - ib - ic) / 3.0f, be = (ib - ic) / (2.0f * SQRT3_2);
    return (dq_t){c * al + s * be, c * be - s * al};
}

void svm(dq_t v, float s, float c, float vbat, float duty[3])
{
    float al = (c * v.d - s * v.q) / vbat, be = (s * v.d + c * v.q) / vbat;
    float p[3] = {al, -0.5f * al + SQRT3_2 * be, -0.5f * al - SQRT3_2 * be};
    float hi = fmaxf(p[0], fmaxf(p[1], p[2])), lo = fminf(p[0], fminf(p[1], p[2]));
    for (int i = 0; i < 3; i++) {
        float d = 0.5f + p[i] - 0.5f * (hi + lo);
        duty[i] = d < 0.0f ? 0.0f : d > 1.0f ? 1.0f : d;
    }
}

uint8_t mt6701_crc(uint32_t data18)
{
    uint8_t crc = 0;                    /* x^6 + x + 1, MSB first */
    for (int i = 17; i >= 0; i--) {
        uint8_t in = (uint8_t)(((data18 >> i) & 1u) ^ (crc >> 5));
        crc = (uint8_t)((crc << 1) & 0x3Fu);
        if (in)
            crc ^= 0x03u;
    }
    return crc;
}

bool mt6701_decode(uint32_t frame, uint16_t *angle)
{
    uint32_t data = (frame >> 6) & 0x3FFFFu;
    if (mt6701_crc(data) != (frame & 0x3Fu) || (data & 3u))     /* Mg[1:0]: field too strong or weak */
        return false;
    *angle = (uint16_t)(data >> 4);
    return true;
}
