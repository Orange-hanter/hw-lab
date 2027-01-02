#include "power.h"

#include "robot_params.h"

#define SHUNT_LSB   2.5e-6f
#define BUS_LSB     1.25e-3f
#define V_WARN      10.5f       /* 3.5 V per cell at rest: half speed */
#define V_MOD_OFF   9.6f        /* the module is the last to go */
#define T_REST      1.0f        /* s, filter of the rest voltage */
#define T_LOW       2.0f        /* s below VBAT_MIN before the robot sits down */
#define T_SIT       4.0f        /* s, the motors go off even if the body did not get down */
#define T_DRAIN     1.5f        /* s for 1.6 mF on the motor side to discharge, then the joints have to be silent */
#define T_SILENT    0.05f
#define T_LINE      0.01f       /* s for MOT_ON to follow MOT_EN */
#define T_ANSWER    0.8f        /* s from the switch to the first reply of every joint */
#define T_TRIP      0.03f       /* s without a reply of any joint: 7 ticks */
#define T_BLIND     10.0f       /* s without the gauge before the robot sits down */
#define T_FLT       0.05f       /* s, the eFuse of the module tries again and again; the brain ends that */
#define TRIES       3           /* starts into a short heat the switch, see docs/calculations.md of the board */
#define T_AGAIN     1.0f

static void go(power_t *p, power_state_t s)
{
    p->state = s;
    p->t = p->silent = 0.0f;
    p->mot_en = s == PWR_RISE || s == PWR_ON;
    p->sit = false;
    if (s == PWR_RISE)
        p->seen = 0;
}

static void fail(power_t *p, power_fault_t f)
{
    p->fault = f;
    go(p, PWR_FAULT);
}

void power_init(power_t *p)
{
    *p = (power_t){.state = PWR_OFF, .speed = 1.0f};
}

void power_clear(power_t *p)
{
    if (p->state != PWR_FAULT)
        return;
    p->fault = PF_NONE;
    p->tries = 0;
    go(p, PWR_OFF);
}

static void gauge(power_t *p, const power_in_t *in, float dt)
{
    if (!in->gauge_ok) {
        p->blind += dt;
        return;
    }
    p->blind = 0.0f;
    p->vbat = (float)in->bus * BUS_LSB;
    p->ibat = (float)in->shunt * SHUNT_LSB / R_SHUNT;
    p->used_ah += p->ibat * dt / 3600.0f;
    float rest = p->vbat + p->ibat * R_BATTERY;
    p->rest += p->rest > 0.0f ? (rest - p->rest) * dt / T_REST : rest;
    p->low = p->rest < VBAT_MIN ? p->low + dt : 0.0f;
}

static void module(power_t *p, const power_in_t *in, float dt)
{
    p->flt = p->mod_en && in->mod_flt ? p->flt + dt : 0.0f;
    if (p->flt > T_FLT)
        p->mod_off = true;
    if (!in->module)
        p->mod_off = false;             /* switched off by the operator: may be tried again */
    p->mod_en = in->module && !p->mod_off && p->rest > V_MOD_OFF;
}

void power_step(power_t *p, const power_in_t *in, float dt)
{
    bool start = in->run && !p->run_was;
    p->run_was = in->run;
    gauge(p, in, dt);
    module(p, in, dt);
    p->t += dt;
    p->silent = in->alive ? 0.0f : p->silent + dt;
    p->speed = p->blind > 0.1f || p->rest < V_WARN ? 0.5f : 1.0f;

    switch (p->state) {
    case PWR_OFF:
    case PWR_STOPPED:
    case PWR_EMPTY:
        if (!start)
            break;
        if (p->blind > 0.0f || p->rest <= 0.0f)
            fail(p, PF_GAUGE);
        else if (p->rest < VBAT_MIN)
            go(p, PWR_EMPTY);
        else {
            p->tries = 0;
            go(p, PWR_TEST);
        }
        break;
    case PWR_TEST:
        if (!in->run)
            go(p, PWR_OFF);
        else if (in->mot_on && p->t > T_LINE)
            fail(p, PF_LINE);
        else if (p->silent >= T_SILENT && p->t >= (p->tries ? T_AGAIN : 0.0f))
            go(p, PWR_RISE);
        else if (p->t > T_DRAIN && p->silent < T_SILENT)
            fail(p, PF_STUCK);
        break;
    case PWR_RISE:
        p->seen |= in->alive;
        if (!in->run)
            go(p, PWR_OFF);
        else if (!in->mot_on && p->t > T_LINE)
            go(p, PWR_STOPPED);
        else if (p->seen == 0xFF)
            go(p, PWR_ON);
        else if (p->t > T_ANSWER) {
            if (p->seen)
                fail(p, PF_JOINT);
            else if (++p->tries >= TRIES)
                fail(p, PF_NO_VOLTAGE);
            else
                go(p, PWR_TEST);
        }
        break;
    case PWR_ON:
        p->quiet = in->mot_on ? 0.0f : p->quiet + dt;
        if (p->quiet > T_LINE)
            go(p, PWR_STOPPED);
        else if (p->silent > T_TRIP)
            fail(p, PF_TRIP);
        else if (p->sit) {
            if (in->sat || p->t > T_SIT)
                go(p, in->run ? PWR_EMPTY : PWR_OFF);
        } else if (!in->run || p->low > T_LOW || p->blind > T_BLIND) {
            p->sit = true;
            p->t = 0.0f;
        }
        break;
    case PWR_FAULT:
        break;
    }
}
