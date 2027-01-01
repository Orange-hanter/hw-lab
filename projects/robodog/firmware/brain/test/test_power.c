/* Host test of power.c with a small model of the board: switch, button, capacitors, joints. */
#include <assert.h>
#include <math.h>
#include <stdio.h>

#include "power.h"
#include "robot_params.h"

#define DT (1.0f / CTRL_HZ)

static struct {
    float volt, amp, motor;             /* battery at rest, its current, voltage behind the switch */
    bool pressed, shorted, stuck, tripped, line_short;
    uint8_t dead;
} w;
static power_in_t in;
static power_t p;

static void setup(void)
{
    w = (typeof(w)){.volt = 11.8f, .amp = 1.0f};
    in = (power_in_t){.gauge_ok = true};
    power_init(&p);
}

static void run(float s)
{
    for (int n = (int)lroundf(s / DT); n > 0; n--) {
        bool en = (p.mot_en && !w.pressed) || w.line_short;
        if (!en)
            w.tripped = false;
        else if (w.shorted)
            w.tripped = true;
        bool on = (en && !w.tripped) || w.stuck;
        w.motor = on ? w.volt : w.motor * (1.0f - DT / 0.15f);
        in.mot_on = en;
        in.alive = w.motor > 5.5f ? (uint8_t)~w.dead : 0;
        in.bus = (uint16_t)((w.volt - w.amp * R_BATTERY) / 1.25e-3f);
        in.shunt = (int16_t)(w.amp * R_SHUNT / 2.5e-6f);
        power_step(&p, &in, DT);
    }
}

static void started(void)
{
    setup();
    run(0.2f);
    assert(p.state == PWR_OFF && !p.mot_en);
    in.run = true;
    run(0.3f);
    assert(p.state == PWR_ON && p.mot_en && p.speed == 1.0f);
}

static void test_gauge(void)
{
    started();
    w.amp = 6.0f;
    run(5.0f);
    assert(fabsf(p.ibat - 6.0f) < 0.01f && fabsf(p.rest - 11.8f) < 0.01f);      /* the load does not look like an empty battery */
    setup();
    w.amp = -2.0f;                                              /* braking charges */
    run(36.0f);
    assert(fabsf(p.used_ah + 0.02f) < 1e-3f);
}

static void test_button(void)
{
    started();
    w.pressed = true;
    run(0.02f);
    assert(p.state == PWR_STOPPED && !p.mot_en);
    w.pressed = false;
    run(3.0f);
    assert(p.state == PWR_STOPPED);                             /* does not start again by itself */
    in.run = false, run(0.1f), in.run = true;
    run(1.0f);
    assert(p.state == PWR_ON);
    setup();                                                    /* pressed before the start */
    w.pressed = true;
    run(0.1f), in.run = true, run(1.0f);
    assert(p.state == PWR_STOPPED && !p.mot_en);
}

static void test_faults(void)
{
    setup();
    w.stuck = true;
    run(0.1f), in.run = true, run(3.0f);
    assert(p.fault == PF_STUCK && !p.mot_en);
    power_clear(&p);
    run(3.0f);
    assert(p.state == PWR_OFF);                                 /* run is still held: a new request is needed */

    setup();
    w.line_short = true;
    run(0.1f), in.run = true, run(1.0f);
    assert(p.fault == PF_LINE && !p.mot_en);

    setup();
    w.shorted = true;
    run(0.1f), in.run = true;
    int starts = 0;
    for (int i = 0; i < 2500; i++) {
        bool was = p.mot_en;
        run(DT);
        starts += p.mot_en && !was;
    }
    assert(p.fault == PF_NO_VOLTAGE && starts == 3 && !p.mot_en);

    setup();
    w.dead = 0x10;
    run(0.1f), in.run = true, run(2.0f);
    assert(p.fault == PF_JOINT && p.seen == 0xEF && !p.mot_en);

    started();
    w.shorted = true;
    run(1.5f);
    assert(p.fault == PF_TRIP && !p.mot_en);

    started();
    w.dead = 0x03;                                              /* two joints silent: not the switch */
    run(1.0f);
    assert(p.state == PWR_ON);

    setup();
    in.gauge_ok = false;
    run(0.1f), in.run = true, run(0.1f);
    assert(p.fault == PF_GAUGE);
}

static void test_battery(void)
{
    started();
    w.volt = 10.3f;
    run(6.0f);
    assert(p.state == PWR_ON && p.speed == 0.5f && !p.sit);
    w.volt = VBAT_MIN - 0.2f;
    run(8.0f);
    assert(p.sit || p.state == PWR_EMPTY);
    in.sat = true;
    run(0.1f);
    assert(p.state == PWR_EMPTY && !p.mot_en);
    in.run = false, run(0.1f), in.run = true, run(1.0f);
    assert(p.state == PWR_EMPTY && !p.mot_en);

    started();
    in.gauge_ok = false;
    run(1.0f);
    assert(p.state == PWR_ON && p.speed == 0.5f && !p.sit);
    run(10.0f);
    assert(p.sit);

    started();                                                  /* stop on request: down first, then off */
    in.run = false;
    run(0.5f);
    assert(p.sit && p.mot_en);
    in.sat = true;
    run(0.1f);
    assert(p.state == PWR_OFF && !p.mot_en);
}

static void test_module(void)
{
    setup();
    run(0.1f);
    assert(!p.mod_en);
    in.module = true;
    run(0.1f);
    assert(p.mod_en && p.state == PWR_OFF);                     /* works with the motors off */
    in.mod_flt = true;
    run(0.04f);
    assert(p.mod_en);
    run(0.1f);
    assert(!p.mod_en);
    in.mod_flt = false;
    run(5.0f);
    assert(!p.mod_en);
    in.module = false, run(0.1f), in.module = true, run(0.1f);
    assert(p.mod_en);
    w.volt = 9.4f;
    run(6.0f);
    assert(!p.mod_en);
}

int main(void)
{
    test_gauge();
    test_button();
    test_faults();
    test_battery();
    test_module();
    puts("power: ok");
    return 0;
}
