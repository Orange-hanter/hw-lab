#include <math.h>
#include <stddef.h>
#include <string.h>
#include "press.h"

#define DT (1.0f / (float)CTRL_HZ)
#define MS(x) ((uint32_t)((x) * CTRL_HZ / 1000))
#define RPM_W (30.0f / 3.14159265f)          /* rad/s to rpm */

#define T_RELAY MS(40)                       /* contact closed and quiet before the bridge starts */
#define T_BREAK MS(8)                        /* bridge off before the contact opens, so that it does not cut the current */
#define RAMP_RPM 2500.0f                     /* spindle rpm per second */
#define KP 0.0145f                           /* A per rad/s: about 20 rad/s with the rotor alone */
#define KI 0.12f                             /* A per rad */
#define KV 0.35f                             /* share of the current error corrected in one step */
#define I_TRIP 32.0f
#define V_BUS_MIN 19.0f
#define RPM_STOPPED 20.0f
#define DEPTH_OUT 2.0f                       /* mm above the surface where a tap is out */

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

/* ------------------------------------------------------------------ settings */
settings_t settings_checked(const settings_t *s)
{
    settings_t d = {.mode = MODE_DRILL, .material = 0, .tap = 1, .light = 1, .reverse = 0, .diameter = 5.0f, .rpm_manual = 500.0f, .depth_stop = 0.0f};
    if (!s) return d;
    if (s->mode < N_MODES) d.mode = s->mode;
    if (s->material < N_MATERIALS) d.material = s->material;
    if (s->tap < N_TAPS) d.tap = s->tap;
    d.light = s->light == 1;
    d.reverse = s->reverse == 1;
    if (s->diameter >= DRILL_MIN && s->diameter <= DRILL_MAX) d.diameter = s->diameter;
    if (s->rpm_manual >= RPM_MIN && s->rpm_manual <= RPM_MAX) d.rpm_manual = s->rpm_manual;
    if (s->depth_stop >= 0.0f && s->depth_stop <= STROKE) d.depth_stop = s->depth_stop;
    return d;
}

static float cutting_torque(const settings_t *s) { return MATERIALS[s->material].k_torque * s->diameter * s->diameter * s->diameter; }

float press_rpm(const settings_t *s)
{
    float rpm = s->rpm_manual;
    if (s->mode == MODE_TAP) rpm = TAPS[s->tap].rpm;
    if (s->mode == MODE_DRILL) rpm = floorf(1000.0f * MATERIALS[s->material].v_cut / (3.14159265f * s->diameter) / 10.0f + 0.5f) * 10.0f;
    if (s->mode == MODE_DRILL && cutting_torque(s) > TORQUE_GEAR2) rpm = fminf(rpm, 0.9f * RPM_GEAR1_MAX);    /* high gear would stall: slower than the table, in low gear */
    return clampf(rpm, RPM_MIN, RPM_MAX);
}

int press_gear_hint(const settings_t *s) { return press_rpm(s) <= 0.9f * RPM_GEAR1_MAX ? 1 : 2; }

bool press_drill_too_big(const settings_t *s) { return s->mode == MODE_DRILL && s->diameter > MATERIALS[s->material].d_max; }

static bool field_used(const settings_t *s, field_t f)
{
    switch (f) {
    case F_MATERIAL: case F_DIAMETER: return s->mode == MODE_DRILL;
    case F_TAP: return s->mode == MODE_TAP;
    case F_RPM: case F_DIR: return s->mode == MODE_MANUAL;
    default: return true;
    }
}

static uint8_t turned(uint8_t v, int n, int count) { return (uint8_t)((((int)v + n) % count + count) % count); }

static void edit(press_t *p, int n)
{
    settings_t *s = &p->set;
    bool runs = p->state == ST_SPINNING || p->state == ST_STOPPING;
    if (runs && p->field != F_RPM && p->field != F_LIGHT) return;    /* only these two may change while it turns */
    switch (p->field) {
    case F_MODE: s->mode = turned(s->mode, n, N_MODES); break;
    case F_MATERIAL: s->material = turned(s->material, n, N_MATERIALS); break;
    case F_TAP: s->tap = turned(s->tap, n, N_TAPS); break;
    case F_DIR: s->reverse = turned(s->reverse, n, 2); break;
    case F_LIGHT: s->light = turned(s->light, n, 2); break;
    case F_DIAMETER: s->diameter = clampf(floorf(s->diameter * 10.0f + 0.5f + (float)n) / 10.0f, DRILL_MIN, DRILL_MAX); break;
    case F_RPM: s->rpm_manual = clampf(floorf(s->rpm_manual / 10.0f + 0.5f + (float)n) * 10.0f, RPM_MIN, RPM_MAX); break;
    case F_DEPTH: s->depth_stop = clampf(floorf(s->depth_stop * 2.0f + 0.5f + (float)n) / 2.0f, 0.0f, STROKE); break;
    default: break;
    }
    p->dirty = true;
}

/* ------------------------------------------------------------------ inputs */
static void debounce(button_t *b, bool raw)
{
    b->edge = false;
    if (raw == b->on) { b->count = 0; return; }
    if (++b->count >= MS(15)) { b->on = raw; b->count = 0; b->edge = raw; }
}

static void beep(press_t *p, uint32_t ms) { p->t_beep = MS(ms); }

static void menu(press_t *p, const press_in_t *in)
{
    if (in->enc_steps) edit(p, in->enc_steps);
    p->t_enc = p->enc.on ? p->t_enc + 1 : 0;
    if (p->enc.edge) p->enc_done = false;
    if (p->t_enc == MS(700) && !p->enc_done) {       /* long press: the drill touches the surface */
        p->enc_done = true;
        p->depth_zero = in->depth_raw;
        beep(p, 60);
    }
    if (!p->enc.on && !p->enc_done) {                /* released after a short press */
        p->enc_done = true;
        do p->field = (field_t)((p->field + 1) % N_FIELDS); while (!field_used(&p->set, p->field));
    }
    if (!field_used(&p->set, p->field)) p->field = F_MODE;
}

/* ------------------------------------------------------------------ states */
static void go(press_t *p, state_t s)
{
    p->state = s;
    p->t_state = 0;
}

static void halt(press_t *p, end_t why)
{
    p->end = why;
    p->turn_around = false;
    go(p, ST_STOPPING);
}

static void fail(press_t *p, fault_t f)
{
    if (p->state == ST_FAULT) return;
    p->relay_hold = p->state == ST_SPINNING;         /* the bridge goes off first, the contact T_BREAK later */
    p->fault = f;
    p->end = END_NONE;
    beep(p, 400);
    go(p, ST_FAULT);
}

static void run(press_t *p, int dir)
{
    p->dir = dir;
    p->rpm_ramp = p->v = p->i_int = p->i_ref = p->i_lim = p->w_motor = 0.0f;
    p->t_stall = p->t_trip = p->t_fast = p->t_hall = p->hall_seen = 0;
    if (!p->tap_returning) {                         /* nobody moves the gear lever between the two halves of a thread */
        p->gear = -1;
        p->votes = 0;
        p->ratio = GEAR_RATIO[1];                    /* the safe guess: wrong means too slow, never too fast */
        p->trim = 1.0f;
    }
    p->end = END_NONE;
    go(p, ST_SPINNING);
}

static void speed(press_t *p, const press_in_t *in)
{
    uint32_t n = in->hall_edges - p->hall_last;
    p->hall_last = in->hall_edges;
    p->hall_seen += n;
    p->t_hall = n ? 0 : p->t_hall + 1;
    if (n && in->hall_period_us > 0) {
        float rpm = 60e6f / (float)HALL_PPR / (float)in->hall_period_us;
        p->rpm_edge = fminf(rpm, 2.0f * RPM_MAX);
        if (rpm < 2.0f * RPM_MAX) p->rpm += 0.3f * (rpm - p->rpm);      /* shorter periods are noise */
    }
    float upper = 60.0f / (float)HALL_PPR / ((float)(p->t_hall + 1) * DT);  /* no edge for this long: slower than this */
    if (p->rpm > upper && p->t_hall > MS(5)) p->rpm = upper;
    if (p->t_hall > MS(600)) p->rpm = 0.0f;
}

/* Which gear the lever is in, from the back EMF against the hall sensor. Looked at once per hall edge and only at a steady speed:
   while the spindle accelerates the hall period lags behind, and high gear would pass for low gear. */
static void gear(press_t *p, float w_emf, float i)
{
    if (p->t_hall) return;                           /* no new edge in this step */
    bool steady = fabsf(w_emf - p->w_edge) < 0.1f * w_emf;
    p->w_edge = w_emf;
    if (!steady || p->hall_seen < 3 || w_emf < 60.0f || p->rpm_edge < 5.0f || i > 15.0f) { p->votes = 0; return; }
    float seen = w_emf * RPM_W / p->rpm_edge;
    if (p->gear < 0) {
        int g = seen > sqrtf(GEAR_RATIO[0] * GEAR_RATIO[1]) ? 0 : 1;
        p->votes = g == p->vote ? p->votes + 1 : 1;
        p->vote = g;
        if (p->votes < 3) return;
        p->gear = g;
        p->ratio = GEAR_RATIO[g];
        p->rpm_ramp = p->rpm_edge;                   /* go on from the real speed */
        p->i_int = p->i_ref;
    }
    if (w_emf > 120.0f) p->trim += 0.05f * (clampf(p->ratio / seen, 0.8f, 1.25f) - p->trim);
}

/* one step of the motor while the relay is closed; returns the duty */
static float drive(press_t *p, const press_in_t *in)
{
    float i = in->i_motor * (float)p->dir;
    float w_emf = fmaxf(0.0f, (p->v - R_M * i) / KE);
    gear(p, w_emf, i);
    p->w_motor += 0.25f * (w_emf * p->trim - p->w_motor);

    float want = p->gear == 0 ? fminf(p->rpm_target, RPM_GEAR1_MAX) : p->rpm_target;
    p->rpm_ramp += clampf(want - p->rpm_ramp, -RAMP_RPM * DT, RAMP_RPM * DT);
    float w_ref = fminf(p->rpm_ramp * p->ratio / RPM_W, V_MOTOR_MAX / KE);

    /* limits of the current, the smallest wins */
    float torque = p->set.mode == MODE_TAP ? TAPS[p->set.tap].torque : 1e3f;
    if (p->dir < 0) torque = fminf(torque, TORQUE_REV_MAX);
    float per_amp = (p->gear < 0 ? GEAR_RATIO[0] : p->ratio) * GEAR_EFF * KE;     /* gear not known yet: take the stronger one */
    float lim = fminf(I_PEAK, torque / per_amp + I_NOLOAD);
    lim = fminf(lim, P_IN_MAX / fmaxf(p->v, 1.0f));
    float room = (I_CONT * I_CONT - p->i_heat) / (0.1f * I_CONT * I_CONT);        /* fold back over the last 10 % of the heat budget */
    lim = fminf(lim, I_CONT + clampf(room, 0.0f, 1.0f) * (I_PEAK - I_CONT));
    p->i_lim += 0.2f * (lim - p->i_lim);

    float e = w_ref - p->w_motor;
    float i_ref = KP * e + p->i_int;
    if ((i_ref < p->i_lim || e < 0.0f) && (i_ref > 0.0f || e > 0.0f)) p->i_int += KI * e * DT;
    p->i_int = clampf(p->i_int, 0.0f, p->i_lim);
    p->i_ref = clampf(i_ref, 0.0f, p->i_lim);        /* never below zero: the supply cannot take energy back */

    float gain = i > p->i_ref + 3.0f ? 0.9f : KV;     /* a seizing drill: get out of the way at once */
    p->v = clampf(p->v + gain * R_M * (p->i_ref - i), 0.0f, fminf(V_MOTOR_MAX, 0.97f * in->v_bus));
    p->torque = fmaxf(0.0f, i - I_NOLOAD) * KE * p->ratio * GEAR_EFF;
    return in->v_bus > 1.0f ? (float)p->dir * p->v / in->v_bus : 0.0f;
}

static bool lasts(uint32_t *t, bool on, uint32_t ms)
{
    *t = on ? *t + 1 : 0;
    return *t > MS(ms);
}

static void watch(press_t *p, const press_in_t *in)            /* faults that count in every state */
{
    float a = fabsf(in->i_motor);
    p->i_heat += (a * a - p->i_heat) * DT / TAU_THERMAL;
    p->hot = in->t_motor > T_MOTOR_WARN;
    bool high = in->v_bus > V_BUS_MAX;
    if (lasts(&p->t_bus, high || (p->state == ST_SPINNING && in->v_bus < V_BUS_MIN), high ? 3 : 20)) fail(p, high ? FLT_BUS_HIGH : FLT_BUS_LOW);
    if (lasts(&p->t_over, !(a <= I_TRIP), 3)) fail(p, FLT_CURRENT);
    if (lasts(&p->t_leak, (p->state == ST_IDLE || p->state == ST_LOCKED) && a > 2.0f, 50)) fail(p, FLT_BRIDGE);
    if (lasts(&p->t_sense, isnan(in->t_motor) || isnan(in->t_bridge) || in->v_5 < 4.5f || in->v_5 > 5.5f, 100)) fail(p, FLT_SENSOR);
    if (in->t_motor > T_MOTOR_MAX) fail(p, FLT_MOTOR_HOT);
    if (in->t_bridge > T_BRIDGE_MAX) fail(p, FLT_BRIDGE_HOT);
}

static void spinning(press_t *p, const press_in_t *in, press_out_t *out)
{
    bool tap = p->set.mode == MODE_TAP;
    out->relay = true;
    if (p->t_state < T_RELAY) { p->t_hall = 0; return; }
    p->rpm_target = press_rpm(&p->set);
    out->duty = drive(p, in);
    out->bridge_en = true;

    bool full = p->i_ref > 0.95f * p->i_lim;
    bool slow = p->w_motor < 0.3f * p->rpm_ramp * p->ratio / RPM_W;
    /* no hall edges although the back EMF says that the spindle turns: broken sensor, loose ring or slipping coupling */
    float rpm_emf = p->w_motor * RPM_W / (p->gear < 0 ? GEAR_RATIO[0] : p->ratio);
    if (p->t_hall > MS(500) && rpm_emf > 40.0f) { fail(p, FLT_HALL); return; }
    if (!slow && p->t_state > MS(3000) && p->hall_seen < 3) { fail(p, FLT_HALL); return; }
    if (lasts(&p->t_fast, p->rpm > 1.35f * p->rpm_target + 80.0f, 150)) { fail(p, FLT_SPEED); return; }

    bool deep = p->set.depth_stop > 0.0f && p->depth_ready && p->depth >= p->set.depth_stop;
    if (tap && !p->tap_returning) {                              /* depth, pedal or the torque limit of the tap: turn round */
        if (lasts(&p->t_trip, full && slow, 40) || deep || p->pedal.edge) {
            p->depth_ready = false;
            halt(p, END_NONE);
            p->turn_around = true;
        }
        return;
    }
    if (lasts(&p->t_stall, full && slow, 300)) { fail(p, FLT_STALL); return; }
    if (tap) {
        if (p->depth <= fmaxf(-DEPTH_OUT, p->depth_start + 1.0f) || p->pedal.edge || p->t_state > MS(60000)) { halt(p, END_TAP_DONE); beep(p, 120); }
    } else if (deep) {
        p->depth_ready = false;
        halt(p, END_DEPTH);
        beep(p, 250);
    } else if (p->pedal.edge) halt(p, END_BUTTON);
}

void press_init(press_t *p, const settings_t *saved)
{
    memset(p, 0, sizeof *p);
    p->set = settings_checked(saved);
    p->state = ST_LOCKED;
    p->gear = -1;
    p->ratio = GEAR_RATIO[1];
    p->trim = 1.0f;
    p->dir = 1;
    p->enc_done = true;
    p->start.on = p->stop.on = p->pedal.on = p->enc.on = true;   /* taken as pressed until seen released */
    p->i_heat = 0.5f * I_CONT * I_CONT;                          /* the motor may be warm after a restart */
}

void press_step(press_t *p, const press_in_t *in, press_out_t *out)
{
    memset(out, 0, sizeof *out);
    debounce(&p->start, in->start);
    debounce(&p->stop, in->stop);
    debounce(&p->pedal, in->pedal);
    debounce(&p->enc, in->enc_press);
    p->guard_ok = in->guard_closed;
    menu(p, in);
    p->depth = in->depth_raw - p->depth_zero;
    if (p->depth < p->set.depth_stop - 1.0f) p->depth_ready = true;
    speed(p, in);
    p->t_state++;
    watch(p, in);

    /* these act in the same millisecond; the E-stop has already cut the relay and the bridge in hardware */
    bool stop = in->stop || p->stop.on;
    if (!in->estop_ok && p->state != ST_LOCKED) { fail(p, FLT_ESTOP); p->fault = FLT_ESTOP; p->relay_hold = false; }
    if (p->state == ST_SPINNING && (stop || !in->guard_closed)) halt(p, stop ? END_BUTTON : END_GUARD);
    if (p->state == ST_STOPPING && p->turn_around && (stop || !in->guard_closed)) { p->turn_around = false; p->end = stop ? END_BUTTON : END_GUARD; }

    switch (p->state) {
    case ST_LOCKED:
        if (in->estop_ok && !p->start.on && !stop && p->t_state > MS(200)) go(p, ST_IDLE);
        break;
    case ST_IDLE:                                              /* only the START button starts, never the pedal */
        if (!p->start.edge) break;
        if (in->guard_closed && !stop && in->v_bus > V_BUS_MIN) {
            p->tap_returning = false;
            p->depth_start = p->depth;
            run(p, p->set.mode == MODE_MANUAL && p->set.reverse ? -1 : 1);
            out->relay = true;
        } else beep(p, 60);
        break;
    case ST_SPINNING:
        spinning(p, in, out);
        break;
    case ST_STOPPING:                                          /* bridge off, then the idle contact puts the 1 ohm resistor across the motor */
        out->relay = p->t_state <= T_BREAK;
        if (p->t_state > MS(60) && (p->rpm < RPM_STOPPED || p->t_hall > MS(400))) {
            if (p->turn_around) { p->turn_around = false; p->tap_returning = true; run(p, -1); out->relay = true; }
            else go(p, ST_IDLE);
        } else if (p->t_state > MS(4000)) fail(p, FLT_BRAKE);
        break;
    case ST_FAULT:
        out->relay = p->relay_hold && p->t_state <= T_BREAK;
        if (p->fault == FLT_ESTOP ? in->estop_ok : p->stop.edge) { p->fault = FLT_NONE; go(p, ST_LOCKED); }
        break;
    }
    if (p->state != ST_SPINNING) {
        out->bridge_en = false;
        out->duty = 0.0f;
        p->v = p->i_ref = p->torque = 0.0f;
    }

    if (p->state == ST_SPINNING || in->t_motor > 50.0f || in->t_bridge > 50.0f) p->t_fan = MS(60000);
    else if (p->t_fan) p->t_fan--;
    out->fan = p->t_fan > 0;
    out->light = p->set.light;
    out->led_start = p->state == ST_SPINNING || (p->state == ST_IDLE && in->guard_closed && p->t_state % MS(1000) < MS(500));
    if (p->t_beep) { p->t_beep--; out->buzzer = true; }
}
