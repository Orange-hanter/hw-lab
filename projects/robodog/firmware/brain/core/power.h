/* Power node as the brain sees it: battery gauge, motor switch, emergency stop, module port (../../../robodog-power).
 * No OS or register access; power_step() is called every control tick.
 *
 * MOT_EN goes through the break contact of the stop button to the motor switch. MOT_ON is read behind the button:
 * low while MOT_EN is high = the button is pressed. The button works without this code.
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    PWR_OFF,                    /* motors without voltage, waits for run */
    PWR_TEST,                   /* switch commanded off: every joint has to be silent */
    PWR_RISE,                   /* switch commanded on: every joint has to answer */
    PWR_ON,
    PWR_STOPPED,                /* the button was pressed; a new request to run is needed */
    PWR_EMPTY,                  /* battery empty, the robot sat down */
    PWR_FAULT,                  /* see fault; left through power_clear() */
} power_state_t;

typedef enum {
    PF_NONE,
    PF_STUCK,                   /* joints answer with the switch off: it does not open, or a joint has another supply */
    PF_LINE,                    /* MOT_ON high with MOT_EN low: short in the cable of the button, the button is dead */
    PF_NO_VOLTAGE,              /* no joint answers with the switch on: short or open circuit behind it */
    PF_JOINT,                   /* some joints do not answer */
    PF_TRIP,                    /* the switch opened by itself while running */
    PF_GAUGE,                   /* no battery gauge at the start */
} power_fault_t;

typedef struct {
    bool gauge_ok;              /* INA226 answered in this tick */
    int16_t shunt;              /* its shunt register, 2.5 uV */
    uint16_t bus;               /* its bus register, 1.25 mV */
    bool mot_on;                /* read back behind the button */
    bool mod_flt;               /* module port: over-current or over-temperature */
    uint8_t alive;              /* joints that replied in this tick */
    bool run, module;           /* wanted by the operator */
    bool sat;                   /* the body is down */
} power_in_t;

typedef struct {
    power_state_t state;
    power_fault_t fault;
    bool mot_en, mod_en;        /* outputs */
    float speed;                /* 0..1, factor for the speed command */
    bool sit;                   /* lower the body, then the motors go off */
    float vbat, ibat;           /* V, A; + = out of the battery */
    float rest;                 /* V, filtered battery voltage without the drop over its resistance */
    float used_ah;
    float t, silent, quiet, low, blind, flt;            /* s, timers */
    uint8_t seen;               /* joints that replied since the switch went on */
    uint8_t tries;
    bool run_was, mod_off;
} power_t;

void power_init(power_t *p);
void power_step(power_t *p, const power_in_t *in, float dt);
void power_clear(power_t *p);   /* the operator has looked at the fault */
