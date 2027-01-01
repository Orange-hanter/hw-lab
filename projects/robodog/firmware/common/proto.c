#include "proto.h"

#include "robot_params.h"

/* Symmetric ranges use an odd number of codes, so that zero is exact: a zero torque stays zero. */
static uint32_t enc(float v, float max, unsigned bits)
{
    int32_t half = (int32_t)(1u << (bits - 1)) - 1;
    if (!(v > -max))                    /* also catches NaN */
        return v != v ? (uint32_t)half : 0u;
    if (v > max)
        v = max;
    float s = v / max * (float)half;
    return (uint32_t)((int32_t)(s < 0.0f ? s - 0.5f : s + 0.5f) + half);
}

static float dec(uint32_t u, float max, unsigned bits)
{
    int32_t half = (int32_t)(1u << (bits - 1)) - 1;
    float v = (float)((int32_t)u - half) / (float)half * max;
    return v > max ? max : v;
}

static uint32_t enc_pos(float v, float max, unsigned bits)
{
    float top = (float)((1u << bits) - 1u);
    if (!(v > 0.0f))
        return 0u;
    return v >= max ? (1u << bits) - 1u : (uint32_t)(v / max * top + 0.5f);
}

static float dec_pos(uint32_t u, float max, unsigned bits)
{
    return (float)u / (float)((1u << bits) - 1u) * max;
}

void cmd_pack(const can_cmd_t *c, uint8_t d[8])
{
    uint32_t p = enc(c->q, P_MAX, 16), v = enc(c->dq, V_MAX_J, 12), t = enc(c->tau, T_MAX, 12);
    uint32_t kp = enc_pos(c->kp, KP_MAX, 12), kd = enc_pos(c->kd, KD_MAX, 12);
    d[0] = (uint8_t)(p >> 8);
    d[1] = (uint8_t)p;
    d[2] = (uint8_t)(v >> 4);
    d[3] = (uint8_t)((v << 4) | (kp >> 8));
    d[4] = (uint8_t)kp;
    d[5] = (uint8_t)(kd >> 4);
    d[6] = (uint8_t)((kd << 4) | (t >> 8));
    d[7] = (uint8_t)t;
}

void cmd_unpack(const uint8_t d[8], can_cmd_t *c)
{
    c->q = dec(((uint32_t)d[0] << 8) | d[1], P_MAX, 16);
    c->dq = dec(((uint32_t)d[2] << 4) | (d[3] >> 4), V_MAX_J, 12);
    c->kp = dec_pos(((uint32_t)(d[3] & 15u) << 8) | d[4], KP_MAX, 12);
    c->kd = dec_pos(((uint32_t)d[5] << 4) | (d[6] >> 4), KD_MAX, 12);
    c->tau = dec(((uint32_t)(d[6] & 15u) << 8) | d[7], T_MAX, 12);
}

void reply_pack(const can_reply_t *r, uint8_t d[8])
{
    uint32_t p = enc(r->q, P_MAX, 16), v = enc(r->dq, V_MAX_J, 12), t = enc(r->tau, T_MAX, 12);
    float tc = r->temp + 40.0f;         /* -40..215 degC */
    d[0] = (uint8_t)(p >> 8);
    d[1] = (uint8_t)p;
    d[2] = (uint8_t)(v >> 4);
    d[3] = (uint8_t)((v << 4) | (t >> 8));
    d[4] = (uint8_t)t;
    d[5] = !(tc > 0.0f) ? 0u : tc > 255.0f ? 255u : (uint8_t)(tc + 0.5f);
    d[6] = r->fault;
    d[7] = (uint8_t)((r->foot << 2) | (r->state & 3u));
}

void reply_unpack(const uint8_t d[8], can_reply_t *r)
{
    r->q = dec(((uint32_t)d[0] << 8) | d[1], P_MAX, 16);
    r->dq = dec(((uint32_t)d[2] << 4) | (d[3] >> 4), V_MAX_J, 12);
    r->tau = dec(((uint32_t)(d[3] & 15u) << 8) | d[4], T_MAX, 12);
    r->temp = (float)d[5] - 40.0f;
    r->fault = d[6];
    r->state = d[7] & 3u;
    r->foot = d[7] >> 2;
}

float foot_travel(uint8_t foot)
{
    return foot == 0u ? -1.0f : (float)(foot - 1u) / 62.0f * FOOT_TRAVEL;
}
