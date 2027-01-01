/* One robodog joint: impedance control on top of FOC, protection, encoder calibration.
 * No register access. The port calls joint_fast() from the PWM interrupt and joint_can() on reception. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#include "foc.h"
#include "foot.h"
#include "proto.h"

#define FAST_HZ     20000       /* current loop; PWM 40 kHz */
#define SLOW_DIV    4           /* impedance and protection at 5 kHz */

typedef enum { ST_IDLE, ST_RUN, ST_CALIB, ST_FAULT } joint_state_t;      /* two bits in the CAN reply */

enum {                          /* latched until SVC_CLEAR */
    F_OVERCURRENT = 1, F_OVERVOLT = 2, F_UNDERVOLT = 4, F_ENCODER = 8, F_TEMP = 16, F_CALIB = 32,
    F_NOT_CALIBRATED = 64,
};

typedef struct {                /* kept in flash */
    float elec_offset;          /* rad: electrical angle at encoder zero */
    int8_t dir;                 /* +1 / -1: encoder against phase order */
    int8_t joint_dir;           /* +1 / -1: joint against motor, set per position on the robot */
    bool calibrated, zeroed;
    float zero;                 /* rad: encoder angle (in motor direction) at joint angle zero, modulo one turn */
    float q_boot;               /* rad, joint angle at power-up: folded against the stops, right within +-24 deg */
    float q_min, q_max;         /* rad, soft stops */
    float foot_level;           /* light of the foot sensor at no load, 0 = no foot on this joint */
} joint_cfg_t;

typedef struct {
    float ia, ib, ic;           /* A, into the motor */
    float vbat;                 /* V */
    float t_mot, t_fet;         /* degC */
    uint32_t enc_frame;         /* MT6701 SSI frame */
} joint_meas_t;

typedef struct {
    float duty[3];
    bool enable;                /* false: all six switches off */
} joint_pwm_t;

typedef struct {
    joint_cfg_t cfg;
    joint_state_t state;
    uint8_t fault;
    can_cmd_t cmd;
    uint32_t cmd_age;           /* fast ticks */
    uint32_t tick;
    cc_t cc;
    bool enc_seen;
    uint8_t enc_bad;
    uint16_t enc_raw;
    int32_t turns;
    float th_m;                 /* motor angle, rad, unwrapped, in encoder direction */
    float pll_th, pll_w;        /* tracking filter: motor angle and speed */
    float q, dq;                /* joint side */
    float iq_ref;
    dq_t i;
    float heat;                 /* thermal model: filtered iq^2, A^2 */
    float t_mot;
    uint8_t oc_count;
    uint32_t cal_tick;
    float cal_start, cal_sin, cal_cos;
    foot_t foot;                /* fed by the port with foot_sample(); a broken sensor does not stop the joint */
    float foot_light;           /* last reading, for SVC_FOOT */
} joint_t;

void joint_init(joint_t *j, const joint_cfg_t *cfg);
void joint_foot(joint_t *j, float lit, float dark);     /* FOOT_HZ, ADC with the LED on and off, 0..1 of the supply */
void joint_fast(joint_t *j, const joint_meas_t *m, joint_pwm_t *out);
/* true: d[8] holds the reply to send with id CAN_ID_REPLY + node */
bool joint_can(joint_t *j, uint8_t node, uint32_t id, const uint8_t *data, uint8_t len, uint8_t reply[8]);
