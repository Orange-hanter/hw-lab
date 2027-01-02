/* Drill press controller: no hardware here. Call press_step() CTRL_HZ times a second with measured values, apply the outputs. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "params.h"

typedef enum { ST_LOCKED, ST_IDLE, ST_SPINNING, ST_STOPPING, ST_FAULT } state_t;
typedef enum { MODE_DRILL, MODE_TAP, MODE_MANUAL, N_MODES } press_mode_t;
typedef enum {
    FLT_NONE, FLT_ESTOP, FLT_BUS_HIGH, FLT_BUS_LOW, FLT_CURRENT, FLT_BRIDGE, FLT_MOTOR_HOT, FLT_BRIDGE_HOT, FLT_SENSOR, FLT_HALL, FLT_STALL, FLT_SPEED, FLT_BRAKE, N_FAULTS
} fault_t;
typedef enum { END_NONE, END_BUTTON, END_GUARD, END_DEPTH, END_TAP_DONE, N_ENDS } end_t; /* why the last run ended without a fault */
typedef enum { F_MODE, F_MATERIAL, F_DIAMETER, F_TAP, F_RPM, F_DIR, F_DEPTH, F_LIGHT, N_FIELDS } field_t;

typedef struct {           /* kept in flash */
    uint8_t mode, material, tap, light, reverse;
    float diameter, rpm_manual, depth_stop;   /* mm, rpm, mm (0 = off) */
} settings_t;

typedef struct {
    float i_motor;         /* A, signed, + = forward */
    float v_bus, v_5;      /* V */
    float depth_raw;       /* mm, grows when the head goes down */
    float t_motor, t_bridge; /* degC, NAN when the sensor is open or shorted */
    uint32_t hall_edges;   /* counter, wraps */
    uint32_t hall_period_us; /* between the last two edges */
    bool start, stop, pedal, guard_closed, estop_ok, enc_press; /* true = pressed / closed / ok, not debounced */
    int enc_steps;         /* since the last call */
} press_in_t;

typedef struct {
    float duty;            /* -1..1 of the bus voltage */
    bool bridge_en, relay, fan, light, led_start, buzzer;
} press_out_t;

typedef struct { bool on, edge; uint8_t count; } button_t;

typedef struct {
    settings_t set;
    state_t state;
    fault_t fault;
    end_t end;
    field_t field;
    button_t start, stop, pedal, enc;
    bool guard_ok;
    int dir;               /* +1 forward, -1 reverse */
    bool tap_returning, turn_around, relay_hold;
    uint32_t t_state;      /* ticks in this state */
    float rpm_target, rpm_ramp;
    int gear;              /* 0, 1 = known; -1 = not yet */
    int vote, votes;
    float ratio;
    float trim;            /* hall speed / speed from the back EMF */
    float v, i_int, i_ref, i_lim, i_heat;   /* V, A, A, A, A^2 */
    float w_motor;         /* rad/s */
    float rpm, rpm_edge;   /* spindle, from the hall sensor: smoothed, last period */
    float w_edge;          /* back EMF speed at the last edge */
    float torque;          /* N*m at the spindle */
    uint32_t hall_last, hall_seen, t_hall;
    uint32_t t_stall, t_over, t_leak, t_bus, t_fast, t_trip, t_sense, t_beep, t_enc, t_fan;
    bool enc_done;
    float depth, depth_zero, depth_start;
    bool depth_ready;      /* above the stop, so crossing it counts */
    bool hot;              /* warning only */
    bool dirty;            /* settings changed; cleared by whoever saves them */
} press_t;

void press_init(press_t *p, const settings_t *saved); /* saved may be NULL or nonsense */
void press_step(press_t *p, const press_in_t *in, press_out_t *out);
float press_rpm(const settings_t *s);      /* speed that START will give */
int press_gear_hint(const settings_t *s);  /* 1 or 2: gear to select by hand */
bool press_drill_too_big(const settings_t *s);
settings_t settings_checked(const settings_t *s);

/* raw codes of the MCP3208 on drill-press-ctl to physical values */
enum { CH_CURRENT, CH_DEPTH, CH_BUS, CH_T_MOTOR, CH_T_BRIDGE, CH_R_IS, CH_L_IS, CH_5V, N_CH };
#define ADC_FULL 4095.0f
float adc_ntc(uint16_t code);
float adc_bus(uint16_t code);
float adc_5v(uint16_t code);
float adc_depth(uint16_t code);
float adc_ratio(uint16_t code, uint16_t code_5v);                 /* current sensor against its own supply */
float adc_current(uint16_t code, uint16_t code_5v, float zero);   /* zero: adc_ratio() at 0 A */

/* display: 8 pages of 128 columns, bit 0 is the top row */
void ui_draw(const press_t *p, uint8_t fb[8][128]);
int ui_lost_characters(void);              /* without a glyph or beyond the right edge since start, for the tests */
