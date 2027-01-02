/* The control core against a model of the motor, the gearbox, the brake relay and the operator. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "press.h"

static int checks, failed;
#define CHECK(c, ...) do { checks++; if (!(c)) { failed++; printf("%s:%d: %s: ", __FILE__, __LINE__, #c); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* ---------------------------------------------------------------- plant */
typedef struct {
    press_t p;
    press_in_t in;
    press_out_t out;
    int gear;                        /* real lever position */
    double ke, r, i, w, angle;       /* motor: A, rad/s; spindle: edges */
    double load;                     /* N*m at the spindle, against the rotation */
    double viscous;                  /* N*m per rpm of the spindle */
    double v_supply;                 /* V */
    double held;                     /* rad/s: the motor turns at this speed whatever the brake does */
    bool hall_dead, locked, contact_cut_current;
    double t, t_edge;
    double i_max, v_bus_max, back;   /* back: largest current pushed into the supply */
    bool relay_was;
    unsigned seed;
} rig_t;

static double noise(rig_t *r) { r->seed = r->seed * 1103515245u + 12345u; return ((double)((r->seed >> 16) & 0x7fff) / 16384.0 - 1.0); }

static void step(rig_t *r)
{
    press_step(&r->p, &r->in, &r->out);
    bool relay = r->out.relay && r->in.estop_ok, bridge = r->out.bridge_en && r->in.estop_ok;
    if (r->relay_was && !relay && fabs(r->i) > 3.0) r->contact_cut_current = true;
    r->relay_was = relay;
    const int N = 20;
    const double dt = 1.0 / CTRL_HZ / N, ratio = (double)GEAR_RATIO[r->gear];
    for (int k = 0; k < N; k++) {
        double e = r->ke * r->w, di;
        if (relay && bridge) di = ((double)r->out.duty * r->v_supply - e - r->r * r->i) / 1e-4;
        else if (relay) di = -(r->i > 0 ? 1 : r->i < 0 ? -1 : 0) * (r->v_supply + 1.0) / 1e-4;       /* body diodes return the energy of the winding */
        else di = (-e - (r->r + 1.0) * r->i) / 1e-4;                                                /* brake resistor */
        double was = r->i;
        r->i += di * dt;
        if (relay && !bridge && was * r->i < 0) r->i = 0;
        double spin = r->w > 0 ? 1 : r->w < 0 ? -1 : 0, rpm = fabs(r->w) * 9.5493 / ratio;
        double against = (double)(KE * I_NOLOAD) + (r->load + r->viscous * rpm) / ratio / (double)GEAR_EFF;
        double drive = r->ke * r->i, j = 6e-6 + 1e-4 / ratio / ratio;
        if (r->locked) { r->w *= 1.0 - dt / 0.005; if (fabs(r->w) < 1) r->w = 0; continue; }      /* the spider of the coupling gives a few ms */
        if (spin == 0) { if (fabs(drive) > against) r->w += (drive - (drive > 0 ? against : -against)) / j * dt; }
        else {
            double w = r->w + (drive - spin * against) / j * dt;
            r->w = w * r->w < 0 ? 0 : w;
        }
        if (r->held > 0) r->w = r->held;
        r->t += dt;
        r->angle += fabs(r->w) / ratio / 6.283185 * HALL_PPR * dt;
        if (r->angle >= 1.0) {
            r->angle -= 1.0;
            if (!r->hall_dead) { r->in.hall_edges++; r->in.hall_period_us = (uint32_t)((r->t - r->t_edge) * 1e6); }
            r->t_edge = r->t;
        }
    }
    if (fabs(r->i) > r->i_max) r->i_max = fabs(r->i);
    double push = relay && bridge ? -(double)r->out.duty * r->i : 0;
    if (push > r->back) r->back = push;
    /* the sensor sits in the wire of the motor, before the relay */
    r->in.i_motor = (float)((relay ? r->i : 0) + 0.15 * noise(r));
    r->in.v_bus = (float)(r->v_supply - 0.02 * fabs(r->i) + 0.05 * noise(r));
    r->in.enc_steps = 0;
    if (!r->in.estop_ok || !r->in.guard_closed) CHECK(!r->out.bridge_en && r->out.duty == 0.0f, "drive with the guard or the E-stop open");
    if (r->out.bridge_en) CHECK(r->out.relay, "bridge on with the brake resistor connected");
}

static void run_ms(rig_t *r, int ms) { for (int k = 0; k < ms * CTRL_HZ / 1000; k++) step(r); }
static void press_button(rig_t *r, bool *b) { *b = true; run_ms(r, 60); *b = false; run_ms(r, 30); }
static double rpm(const rig_t *r) { return fabs(r->w) * 9.5493 / (double)GEAR_RATIO[r->gear]; }

static rig_t rig(int mode, int gear, float set_rpm)
{
    rig_t r;
    memset(&r, 0, sizeof r);
    settings_t s = settings_checked(NULL);
    s.mode = (uint8_t)mode;
    s.rpm_manual = set_rpm;
    press_init(&r.p, &s);
    r.gear = gear; r.ke = (double)KE; r.r = (double)R_M; r.v_supply = 24.0; r.seed = 7;
    r.in = (press_in_t){.v_bus = 24.0f, .v_5 = 5.0f, .t_motor = 25.0f, .t_bridge = 25.0f, .guard_closed = true, .estop_ok = true, .depth_raw = 5.0f};
    run_ms(&r, 400);
    CHECK(r.p.state == ST_IDLE, "state %d", (int)r.p.state);
    return r;
}

/* ---------------------------------------------------------------- tests */
static fault_t fault_after(rig_t *r, int ms) { run_ms(r, ms); return r->p.fault; }

static void speed_holds(void)
{
    const float want[2][3] = {{60, 200, 330}, {150, 700, 1200}};
    for (int g = 0; g < 2; g++) for (int k = 0; k < 3; k++) for (int off = -1; off <= 1; off++) {
        rig_t r = rig(MODE_MANUAL, g, want[g][k]);
        r.ke *= 1.0 + 0.08 * off; r.r *= 1.0 + 0.2 * off;            /* a donor that differs from the data sheet */
        press_button(&r, &r.in.start);
        run_ms(&r, 6000);
        CHECK(r.p.state == ST_SPINNING, "gear %d rpm %g: state %d fault %d", g + 1, (double)want[g][k], (int)r.p.state, (int)r.p.fault);
        CHECK(r.p.gear == g, "gear %d taken for %d at %g rpm", g + 1, r.p.gear + 1, (double)want[g][k]);
        double tol = want[g][k] < 100 ? 0.15 : 0.06;
        CHECK(fabs(rpm(&r) / (double)want[g][k] - 1.0) < tol, "gear %d: %g rpm instead of %g (motor %+d)", g + 1, rpm(&r), (double)want[g][k], off);
        double idle = rpm(&r);
        r.load = g ? 1.0 : 4.0;
        run_ms(&r, 3000);
        CHECK(rpm(&r) > 0.9 * idle, "gear %d: %g rpm of %g under load", g + 1, rpm(&r), idle);
        CHECK(r.i_max < 27.0, "%g A", r.i_max);
        CHECK(r.back < 1.0, "%g A into the supply", r.back);
    }
}

static void stops_fast(void)
{
    rig_t r = rig(MODE_MANUAL, 1, 1500);
    press_button(&r, &r.in.start);
    run_ms(&r, 3000);
    double before = rpm(&r);
    r.in.stop = true;
    int ms = 0;
    while (rpm(&r) > 20 && ms < 5000) { run_ms(&r, 1); ms++; }
    CHECK(before > 1400 && ms < 800, "from %g rpm in %d ms", before, ms);
    CHECK(!r.contact_cut_current, "the relay cut the motor current");
    run_ms(&r, 600);
    CHECK(r.p.state == ST_IDLE && r.p.end == END_BUTTON, "state %d", (int)r.p.state);
    CHECK(r.i_max < 27.0, "%g A while braking", r.i_max);

    for (int why = 0; why < 2; why++) {                              /* under load: the contact opens only after the bridge has let the current decay */
        r = rig(MODE_MANUAL, 1, 900);
        press_button(&r, &r.in.start);
        r.load = 1.0;
        run_ms(&r, 2000);
        CHECK(r.i > 8.0, "%g A, no load to speak of", r.i);
        if (why) r.in.t_motor = 91.0f; else r.in.stop = true;
        run_ms(&r, 100);
        CHECK(!r.out.relay && !r.contact_cut_current, "the relay cut the motor current");
    }

    r = rig(MODE_MANUAL, 1, 900);                                    /* brake resistor broken off and something keeps it turning */
    press_button(&r, &r.in.start); run_ms(&r, 2000);
    r.held = r.w;
    r.in.stop = true;
    CHECK(fault_after(&r, 4500) == FLT_BRAKE, "fault %d", (int)r.p.fault);
}

static void never_starts_by_itself(void)
{
    rig_t r = rig(MODE_MANUAL, 1, 500);
    settings_t s = r.p.set;
    press_init(&r.p, &s);                                            /* power returns while START is held or welded */
    r.in.start = true;
    run_ms(&r, 3000);
    CHECK(r.p.state == ST_LOCKED && !r.out.relay, "state %d", (int)r.p.state);
    r.in.start = false;
    run_ms(&r, 500);
    CHECK(r.p.state == ST_IDLE, "state %d", (int)r.p.state);
    r.in.guard_closed = false;
    press_button(&r, &r.in.start);
    CHECK(r.p.state == ST_IDLE, "started with the guard open");
    r.in.guard_closed = true;
    run_ms(&r, 500);
    CHECK(r.p.state == ST_IDLE, "closing the guard started it");
    for (int mode = 0; mode < N_MODES; mode++) {                     /* the pedal, or STOP plugged into its socket */
        r.p.set.mode = (uint8_t)mode;
        press_button(&r, &r.in.pedal);
        CHECK(r.p.state == ST_IDLE, "the pedal started mode %d", mode);
    }
    r.in.stop = true;                                                /* broken wire of STOP */
    press_button(&r, &r.in.start);
    CHECK(r.p.state == ST_IDLE, "started with STOP open");
}

static void guard_and_estop(void)
{
    rig_t r = rig(MODE_MANUAL, 1, 900);
    press_button(&r, &r.in.start);
    run_ms(&r, 1500);
    r.in.guard_closed = false;
    run_ms(&r, 1);
    CHECK(!r.out.bridge_en, "one step after the guard opened");
    run_ms(&r, 1500);
    CHECK(r.p.state == ST_IDLE && r.p.end == END_GUARD && rpm(&r) < 20, "state %d, %g rpm", (int)r.p.state, rpm(&r));
    r.in.guard_closed = true;
    press_button(&r, &r.in.start);
    run_ms(&r, 1500);
    r.in.estop_ok = false;
    run_ms(&r, 1);
    CHECK(r.p.fault == FLT_ESTOP && !r.out.bridge_en && !r.out.relay, "fault %d", (int)r.p.fault);
    run_ms(&r, 1000);
    CHECK(rpm(&r) < 20, "%g rpm", rpm(&r));
    r.in.estop_ok = true;
    run_ms(&r, 1000);
    CHECK(r.p.state == ST_IDLE && !r.out.relay, "released E-stop: state %d", (int)r.p.state);
}


static void faults(void)
{
    rig_t r = rig(MODE_MANUAL, 1, 900);
    press_button(&r, &r.in.start); run_ms(&r, 1500);
    r.locked = true;
    int ms = 0;
    while (r.p.state == ST_SPINNING && ms < 3000) { run_ms(&r, 1); ms++; }
    CHECK(r.p.fault == FLT_STALL && ms < 700, "fault %d in %d ms", (int)r.p.fault, ms);
    CHECK(r.i_max < 40.0, "%g A into a locked spindle", r.i_max);
    r.in.start = true; run_ms(&r, 500);
    CHECK(r.p.state == ST_FAULT, "START cleared a fault");
    r.in.start = false;
    r.locked = false;
    press_button(&r, &r.in.stop); run_ms(&r, 400);
    CHECK(r.p.state == ST_IDLE, "STOP did not clear the fault");

    for (int k = 0; k < 2; k++) {                                    /* hall sensor dead from the start, slow and fast */
        r = rig(MODE_MANUAL, 1, k ? 900 : 60); r.hall_dead = true;
        press_button(&r, &r.in.start);
        CHECK(fault_after(&r, 4000) == FLT_HALL, "fault %d", (int)r.p.fault);
    }
    r = rig(MODE_MANUAL, 1, 900);                                    /* and dying on the way */
    press_button(&r, &r.in.start); run_ms(&r, 2000);
    r.hall_dead = true;
    CHECK(fault_after(&r, 1000) == FLT_HALL, "fault %d", (int)r.p.fault);

    r = rig(MODE_MANUAL, 0, 330);                                    /* the lever thrown into high gear on the run */
    press_button(&r, &r.in.start); run_ms(&r, 3000);
    r.gear = 1;
    CHECK(fault_after(&r, 400) == FLT_SPEED, "fault %d at %g rpm", (int)r.p.fault, rpm(&r));

    r = rig(MODE_MANUAL, 1, 900); r.v_supply = 28.0;
    CHECK(fault_after(&r, 50) == FLT_BUS_HIGH, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900);
    press_button(&r, &r.in.start); run_ms(&r, 1000); r.v_supply = 12.0;
    CHECK(fault_after(&r, 100) == FLT_BUS_LOW, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900); r.in.t_motor = NAN;
    CHECK(fault_after(&r, 200) == FLT_SENSOR, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900); r.in.t_motor = 91.0f;
    CHECK(fault_after(&r, 5) == FLT_MOTOR_HOT, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900); r.in.t_bridge = 86.0f;
    CHECK(fault_after(&r, 5) == FLT_BRIDGE_HOT, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900);                                    /* current although nothing was asked for */
    for (int k = 0; k < 200; k++) { r.in.i_motor = 5.0f; press_step(&r.p, &r.in, &r.out); }
    CHECK(r.p.fault == FLT_BRIDGE, "fault %d", (int)r.p.fault);
    r = rig(MODE_MANUAL, 1, 900);
    for (int k = 0; k < 10; k++) { r.in.i_motor = k & 1 ? 35.0f : 36.0f; press_step(&r.p, &r.in, &r.out); }
    CHECK(r.p.fault == FLT_CURRENT, "fault %d", (int)r.p.fault);
    for (int k = 0; k < 10; k++) { r.in.i_motor = NAN; press_step(&r.p, &r.in, &r.out); }
    CHECK(!r.out.bridge_en, "drives with an unreadable current");
}

static void heat_limit(void)
{
    rig_t r = rig(MODE_MANUAL, 0, 300);
    press_button(&r, &r.in.start); run_ms(&r, 2000);
    r.load = 6.0;                                                    /* 15 A + 1.85 A: above the continuous rating */
    double first = 0;
    for (int s = 0; s < 120 && r.p.state == ST_SPINNING; s++) { run_ms(&r, 1000); if (s == 1) first = r.i; }
    CHECK(first > 14.0, "%g A at first", first);
    CHECK(sqrt((double)r.p.i_heat) < 1.03 * (double)I_CONT, "rms %g A", sqrt((double)r.p.i_heat));
}

static void power_limit(void)
{
    rig_t r = rig(MODE_MANUAL, 1, 1400);
    press_button(&r, &r.in.start); run_ms(&r, 2000);
    r.viscous = 2.2 / 1500.0;
    double most = 0;
    for (int k = 0; k < 3000 && r.p.state == ST_SPINNING; k++) { run_ms(&r, 1); double w = (double)r.out.duty * r.v_supply * r.i; if (k > 300 && w > most) most = w; }
    CHECK(r.p.state == ST_SPINNING && most > 200 && most < 1.06 * (double)P_IN_MAX, "%g W, state %d", most, (int)r.p.state);
}

static void depth_stop(void)
{
    rig_t r = rig(MODE_DRILL, 1, 0);
    r.p.set.depth_stop = 12.0f;
    r.in.depth_raw = 20.0f;
    r.in.enc_press = true; run_ms(&r, 800); r.in.enc_press = false; run_ms(&r, 50);     /* long press: zero on the surface */
    CHECK(fabsf(r.p.depth) < 0.01f && r.p.field == F_MODE, "depth %g", (double)r.p.depth);
    r.in.depth_raw = 10.0f;
    press_button(&r, &r.in.start); run_ms(&r, 1000);
    while (r.in.depth_raw < 31.9f) { r.in.depth_raw += 0.005f; run_ms(&r, 1); }
    CHECK(r.p.state == ST_SPINNING, "stopped at %g", (double)r.p.depth);
    r.in.depth_raw = 32.1f; run_ms(&r, 2);
    CHECK(!r.out.bridge_en && r.p.end == END_DEPTH, "end %d", (int)r.p.end);
    run_ms(&r, 1500);
    press_button(&r, &r.in.start); run_ms(&r, 500);                    /* started again at the bottom to get the drill out */
    CHECK(r.p.state == ST_SPINNING, "state %d", (int)r.p.state);
}

static void tapping(void)
{
    for (int why = 0; why < 3; why++) {                              /* depth, torque, pedal */
        rig_t r = rig(MODE_TAP, 0, 0);
        r.p.set.tap = 3;
        r.p.set.depth_stop = why ? 0.0f : 10.0f;
        r.in.depth_raw = 20.0f; r.p.depth_zero = 20.0f;
        r.in.depth_raw = 15.0f;
        press_button(&r, &r.in.start); run_ms(&r, 4000);
        CHECK(r.w > 0 && fabs(rpm(&r) / 130.0 - 1) < 0.15, "%g rpm", rpm(&r));
        double most = 0;
        r.load = 1.5;
        while (r.p.state == ST_SPINNING && !r.p.tap_returning && r.in.depth_raw < 45.0f) {
            r.in.depth_raw += 0.002f;
            if (why == 1 && r.in.depth_raw > 28.0f) r.load = 12.0;   /* bottom of the hole */
            if (why == 2 && r.in.depth_raw > 28.0f) r.in.pedal = true;
            run_ms(&r, 1);
            most = fmax(most, r.i);
        }
        r.in.pedal = false;
        double limit = 4.0 / ((double)(GEAR_RATIO[0] * GEAR_EFF * KE)) + (double)I_NOLOAD;
        CHECK(most < 1.3 * limit, "%g A, the tap stands %g A", most, limit);
        CHECK(r.in.depth_raw < 31.0f, "case %d: turned at %g", why, (double)r.in.depth_raw);
        r.load = 1.5;
        run_ms(&r, 2500);
        CHECK(r.p.state == ST_SPINNING && r.w < 0 && r.p.dir < 0, "case %d: state %d, %g rad/s", why, (int)r.p.state, r.w);
        while (r.in.depth_raw > 17.0f && r.p.state == ST_SPINNING) { r.in.depth_raw -= 0.002f; run_ms(&r, 1); }
        run_ms(&r, 1500);
        CHECK(r.p.state == ST_IDLE && r.p.end == END_TAP_DONE, "case %d: state %d end %d", why, (int)r.p.state, (int)r.p.end);
        CHECK(!r.contact_cut_current, "the relay cut the motor current");
    }
    rig_t r = rig(MODE_TAP, 0, 0);                                   /* STOP while it turns round: no reverse */
    press_button(&r, &r.in.start); run_ms(&r, 2000);
    r.in.pedal = true; run_ms(&r, 20); r.in.stop = true; run_ms(&r, 1500);
    CHECK(r.p.state == ST_IDLE && r.p.end == END_BUTTON, "state %d", (int)r.p.state);
}

static void tables(void)
{
    settings_t s = settings_checked(NULL);
    s.mode = MODE_DRILL; s.material = 0; s.diameter = 10.0f;
    CHECK(fabsf(press_rpm(&s) - 400.0f) < 1.0f && press_gear_hint(&s) == 1, "steel 10 mm needs low gear: %g", (double)press_rpm(&s));
    s.diameter = 6.0f;
    CHECK(fabsf(press_rpm(&s) - 1060.0f) < 1.0f && press_gear_hint(&s) == 2, "steel 6 mm: %g", (double)press_rpm(&s));
    s.diameter = 1.0f;
    CHECK(press_rpm(&s) == RPM_MAX, "%g", (double)press_rpm(&s));
    s.material = 1; s.diameter = 13.0f;
    CHECK(press_gear_hint(&s) == 1 && press_drill_too_big(&s), "stainless 13 mm");
    settings_t bad;
    memset(&bad, 0xff, sizeof bad);                                  /* empty flash */
    settings_t d = settings_checked(&bad), e = settings_checked(NULL);
    CHECK(d.mode == e.mode && d.diameter == e.diameter && d.depth_stop == e.depth_stop && d.rpm_manual == e.rpm_manual, "empty flash");
}

static void sensors(void)
{
    /* codes from projects/drill-press-ctl/docs/calculations.md */
    CHECK(fabsf(adc_bus(3238) - 24.0f) < 0.1f, "%g V", (double)adc_bus(3238));
    CHECK(fabsf(adc_5v(3103) - 5.0f) < 0.02f, "%g V", (double)adc_5v(3103));
    CHECK(fabsf(adc_ntc(2048) - 25.0f) < 0.1f, "%g C", (double)adc_ntc(2048));
    CHECK(fabsf(adc_ntc(532) - 75.0f) < 1.5f, "%g C", (double)adc_ntc(532));
    CHECK(fabsf(adc_ntc(350) - 90.0f) < 1.5f, "%g C", (double)adc_ntc(350));
    CHECK(isnan(adc_ntc(5)) && isnan(adc_ntc(4090)), "open and shorted sensor");
    float zero = adc_ratio(1995, 3103);
    CHECK(fabsf(adc_current(3312, 3103, zero) - 25.0f) < 0.3f, "%g A", (double)adc_current(3312, 3103, zero));
    CHECK(fabsf(adc_current(678, 3103, zero) + 25.0f) < 0.3f, "%g A", (double)adc_current(678, 3103, zero));
    CHECK(fabsf(adc_current(1915, 2979, zero)) < 0.3f, "supply at 4,8 V: %g A", (double)adc_current(1915, 2979, zero));
}

static void menu_and_screens(void)
{
    uint8_t fb[8][128];
    rig_t r = rig(MODE_DRILL, 1, 500);
    press_button(&r, &r.in.enc_press);
    CHECK(r.p.field == F_MATERIAL, "field %d", (int)r.p.field);
    r.in.enc_steps = -1; run_ms(&r, 1);
    CHECK(r.p.set.material == N_MATERIALS - 1 && r.p.dirty, "material %d", r.p.set.material);
    press_button(&r, &r.in.enc_press);
    r.in.enc_steps = 500; run_ms(&r, 1);
    CHECK(r.p.set.diameter == DRILL_MAX, "%g", (double)r.p.set.diameter);
    press_button(&r, &r.in.start); run_ms(&r, 300);
    r.in.enc_steps = -5; run_ms(&r, 1);
    CHECK(r.p.set.diameter == DRILL_MAX, "the drill was changed while turning");

    int before = ui_lost_characters(), lit = 0;
    for (int st = 0; st <= ST_FAULT; st++) for (int f = 0; f < N_FAULTS; f++) for (int m = 0; m < N_MODES; m++) for (int k = 0; k < N_MATERIALS; k++) {
        press_t p = r.p;
        p.state = (state_t)st; p.fault = (fault_t)f; p.set.mode = (uint8_t)m; p.set.material = (uint8_t)k; p.set.tap = (uint8_t)(k % N_TAPS);
        p.set.reverse = k & 1; p.set.diameter = 12.9f; p.set.rpm_manual = RPM_MAX; p.set.depth_stop = k & 2 ? 59.5f : 0.0f; p.set.light = k & 1;
        p.dir = k & 1 ? -1 : 1; p.hot = true; p.torque = 12.3f; p.depth = -65.5f; p.rpm = 1600; p.rpm_target = 1600; p.gear = k % 3 - 1; p.end = (end_t)(k % N_ENDS); p.guard_ok = k & 1;
        ui_draw(&p, fb);
        for (int x = 0; x < 128; x++) lit += fb[3][x] != 0;
    }
    CHECK(ui_lost_characters() == before, "%d characters without a glyph or beyond the edge", ui_lost_characters() - before);
    CHECK(lit > 0, "blank screens");
}

static void anything_goes(void)                                      /* random inputs: the outputs stay within the rules */
{
    srand(1);
    press_t p; press_out_t out; uint8_t fb[8][128];
    press_init(&p, NULL);
    press_in_t in = {.v_bus = 24, .v_5 = 5, .t_motor = 25, .t_bridge = 25, .guard_closed = true, .estop_ok = true};
    int ran = 0;
    for (int k = 0; k < 400000; k++) {
        int c = rand() % 4000;
        if (c < 12) in.start = !in.start;
        else if (c < 14) in.stop = !in.stop;
        else if (c < 16) in.guard_closed = !in.guard_closed || rand() % 4;
        else if (c < 17) in.estop_ok = !in.estop_ok;
        else if (c < 20) in.pedal = !in.pedal;
        else if (c < 24) in.enc_press = !in.enc_press;
        else if (c < 26) in.t_motor = rand() % 50 ? 30.0f : 95.0f;
        else if (c == 26) in.v_bus = rand() % 3 ? 24.0f : 28.0f;
        in.enc_steps = rand() % 300 ? 0 : rand() % 21 - 10;
        in.i_motor = out.bridge_en ? (float)(rand() % 300) / 10.0f - 4.0f : 0.0f;
        in.depth_raw = (float)(rand() % 755) / 10.0f;
        if (rand() % 20 == 0) { in.hall_edges++; in.hall_period_us = (uint32_t)(rand() % 200000); }
        press_step(&p, &in, &out);
        ran += out.bridge_en;
        CHECK(fabsf(out.duty) <= 1.0f, "duty %g", (double)out.duty);
        CHECK(!out.bridge_en || (out.relay && in.estop_ok && in.guard_closed && !in.stop && p.state == ST_SPINNING), "bridge on in state %d", (int)p.state);
        CHECK(out.bridge_en || out.duty == 0.0f, "duty without the bridge");
        CHECK(p.i_ref >= 0.0f && p.i_ref <= I_PEAK + 0.01f, "i_ref %g", (double)p.i_ref);
        if (k % 500 == 0) ui_draw(&p, fb);
    }
    CHECK(ran > 1000, "it ran only %d steps", ran);
}

int main(void)
{
    speed_holds(); stops_fast(); never_starts_by_itself(); guard_and_estop(); faults(); heat_limit(); power_limit(); depth_stop(); tapping(); tables(); sensors(); menu_and_screens(); anything_goes();
    printf("%d checks, %d failed\n", checks, failed);
    return failed != 0;
}
