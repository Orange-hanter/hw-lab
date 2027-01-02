/* The joint firmware core against a model of the motor, gear, encoder and CAN. Host only.
 * The model has its own phase order, encoder direction and offset, so calibration is really needed. */
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "joint.h"
#include "robot_params.h"

#define PI 3.14159265358979
static int fails;

static void check(const char *what, double got, double want, double tol)
{
    if (!(fabs(got - want) <= tol)) {
        fails++;
        printf("FAIL %s: got %g, want %g +- %g\n", what, got, want, tol);
    }
}

typedef struct {
    double r, l, flux, id, iq, th, w;   /* motor in its own dq frame, th = mechanical, model direction */
    double j_load, tau_ext, locked;
    double enc_off;                     /* encoder angle at th = 0 */
    int enc_dir;
    double vbat, t_mot;
    int bad_frames;
    double duty_err;
} plant_t;

static plant_t plant0(void)
{
    return (plant_t){.r = MOTOR_R_PH * 1.15, .l = 25e-6, .flux = MOTOR_FLUX, .j_load = 0.004,
                     .enc_off = 1.234, .enc_dir = -1, .vbat = 11.1, .t_mot = 25};
}

static uint32_t frame(const plant_t *p)
{
    double a = fmod(p->enc_off + p->enc_dir * p->th, 2 * PI);
    if (a < 0)
        a += 2 * PI;
    uint32_t data = ((uint32_t)(a / (2 * PI) * 16384.0) & 0x3FFFu) << 4;
    return (data << 6) | mt6701_crc(data);
}

static void sense(plant_t *p, joint_meas_t *m)
{
    double e = POLE_PAIRS * p->th, a[3] = {e, e - 2 * PI / 3, e + 2 * PI / 3};
    float *i[3] = {&m->ia, &m->ib, &m->ic};
    for (int k = 0; k < 3; k++)
        *i[k] = (float)(p->id * cos(a[k]) - p->iq * sin(a[k]));
    m->vbat = (float)p->vbat;
    m->t_mot = (float)p->t_mot;
    m->t_fet = 30;
    m->enc_frame = p->bad_frames > 0 ? (p->bad_frames--, 0x123456u) : frame(p);
}

static void move(plant_t *p, const joint_pwm_t *o, double dt)
{
    double e = POLE_PAIRS * p->th, vd = 0, vq = 0;
    for (int k = 0; k < 3; k++) {
        double a = e - k * 2 * PI / 3, v = (o->duty[k] - 0.5) * p->vbat;
        vd += 2.0 / 3 * v * cos(a);
        vq -= 2.0 / 3 * v * sin(a);
    }
    double we = POLE_PAIRS * p->w;
    if (o->enable) {
        p->id += (vd - p->r * p->id + we * p->l * p->iq) / p->l * dt;
        p->iq += (vq - p->r * p->iq - we * (p->l * p->id + p->flux)) / p->l * dt;
    } else {
        p->id = p->iq = 0;
    }
    double tm = 1.5 * POLE_PAIRS * p->flux * p->iq;             /* motor shaft */
    double tj = tm * GEAR_RATIO, wj = p->w / GEAR_RATIO;
    tj *= tj * wj >= 0 ? GEAR_EFF : 1 / GEAR_EFF;
    double jt = p->j_load + 2.3e-5 * GEAR_RATIO * GEAR_RATIO;
    if (p->locked)
        p->w = 0;
    else
        p->w += (tj + p->tau_ext - 0.01 * wj - 0.02 * tanh(wj / 0.05)) / jt * GEAR_RATIO * dt;
    p->th += p->w * dt;
}

static joint_t J;
static plant_t P;
static joint_pwm_t O;

static void run(double sec)
{
    int n = (int)(sec * FAST_HZ + 0.5);
    for (int i = 0; i < n; i++) {
        joint_meas_t m;
        sense(&P, &m);
        joint_pwm_t next;
        joint_fast(&J, &m, &next);
        for (int k = 0; k < 10; k++)            /* the new duty takes effect one period later */
            move(&P, &O, 1.0 / FAST_HZ / 10);
        O = next;
    }
}

static can_reply_t send(can_cmd_t c)
{
    uint8_t d[8], r[8];
    can_reply_t rep = {0};
    cmd_pack(&c, d);
    if (joint_can(&J, 3, CAN_ID_CMD + 3, d, 8, r))
        reply_unpack(r, &rep);
    return rep;
}

static void svc(uint8_t op, float arg)
{
    uint8_t d[8] = {op}, r[8];
    memcpy(d + 4, &arg, 4);
    joint_can(&J, 3, CAN_ID_SERVICE + 3, d, 8, r);
}

static void drive(can_cmd_t c, double sec)      /* 250 Hz commands, as from the brain */
{
    for (int i = 0; i < (int)(sec * CTRL_HZ + 0.5); i++) {
        send(c);
        run(1.0 / CTRL_HZ);
    }
}

static double true_q(double zero_th) { return P.enc_dir * J.cfg.joint_dir * (P.th - zero_th) / GEAR_RATIO; }

static void fresh(void)
{
    joint_cfg_t c = {.joint_dir = -1, .q_boot = 0.0f, .q_min = -2.0f, .q_max = 2.0f};
    P = plant0();
    memset(&O, 0, sizeof O);
    joint_init(&J, &c);
}

static double ready(void)                       /* calibrated, zeroed, enabled; returns the zero of the model */
{
    fresh();
    run(0.01);
    svc(SVC_CALIBRATE, 0);
    run(2.5);
    svc(SVC_ZERO, 0);
    double z = P.th;
    svc(SVC_ENABLE, 0);
    return z;
}

static void test_proto(void)
{
    can_cmd_t a = {1.234f, -7.5f, 42.0f, 1.25f, -2.5f}, b;
    uint8_t d[8];
    cmd_pack(&a, d);
    cmd_unpack(d, &b);
    check("cmd q", b.q, a.q, 2e-4);
    check("cmd dq", b.dq, a.dq, 0.02);
    check("cmd kp", b.kp, a.kp, 0.03);
    check("cmd kd", b.kd, a.kd, 1e-3);
    check("cmd tau", b.tau, a.tau, 3e-3);
    cmd_pack(&(can_cmd_t){0}, d);
    cmd_unpack(d, &b);
    check("zero stays zero", fabs(b.q) + fabs(b.dq) + b.kp + b.kd + fabs(b.tau), 0, 0);
    cmd_pack(&(can_cmd_t){NAN, 1e9f, NAN, -5, -1e9f}, d);
    cmd_unpack(d, &b);
    check("NaN position", b.q, 0, 0);
    check("clamped speed", b.dq, V_MAX_J, 0);
    check("NaN gain", b.kp, 0, 0);
    check("clamped torque", b.tau, -T_MAX, 0);
    can_reply_t r = {-0.7f, 12, 1.1f, 63, 5, 1, 42}, s;
    reply_pack(&r, d);
    reply_unpack(d, &s);
    check("reply", fabs(s.q - r.q) + fabs(s.dq - r.dq) + fabs(s.tau - r.tau) + fabs(s.temp - r.temp), 0, 0.02);
    check("reply bits", s.foot * 100 + s.fault * 10 + s.state, 4251, 0);
}

static void test_encoder(void)
{
    uint32_t data = 0x1ABCu << 4, f = (data << 6) | mt6701_crc(data);
    uint16_t a;
    check("frame", mt6701_decode(f, &a) ? a : -1, 0x1ABC, 0);
    int undetected = 0;
    for (int i = 0; i < 24; i++)
        for (int k = 0; k <= i; k++)
            undetected += mt6701_decode(f ^ (1u << i) ^ (i == k ? 0u : 1u << k), &a);
    check("1- and 2-bit errors detected", undetected, 0, 0);
    data |= 2;                                  /* magnet too weak */
    check("weak field", mt6701_decode((data << 6) | mt6701_crc(data), &a), 0, 0);
}

static void test_calibration(void)
{
    for (int k = 0; k < 6; k++) {
        fresh();
        P.enc_dir = k & 1 ? 1 : -1;
        P.enc_off = 0.9 * k;
        P.th = 0.31 * k;
        run(0.01);
        svc(SVC_ENABLE, 0);
        check("no torque before calibration", J.state, ST_IDLE, 0);
        svc(SVC_CALIBRATE, 0);
        run(2.5);
        check("calibrated", J.cfg.calibrated && J.state == ST_IDLE, 1, 0);
        check("direction", J.cfg.dir, P.enc_dir, 0);
        /* error of the electrical angle at the present position */
        double e = J.cfg.dir * POLE_PAIRS * (double)J.th_m + J.cfg.elec_offset - POLE_PAIRS * P.th;
        check("electrical offset, rad", remainder(e, 2 * PI), 0, 0.06);
    }
    fresh();
    P.locked = 1;
    run(0.01);
    svc(SVC_CALIBRATE, 0);
    run(2.5);
    check("blocked leg", J.fault, F_CALIB, 0);
    check("bridge off after a failed calibration", O.enable, 0, 0);
}

static void test_control(void)
{
    ready();
    P.locked = 1;
    drive((can_cmd_t){.tau = 1.5f}, 0.2);
    /* what the joint feels in standstill: no gear loss in the model at w = 0 */
    double tau = 1.5 * POLE_PAIRS * P.flux * P.iq * GEAR_RATIO * P.enc_dir * J.cfg.joint_dir;
    check("torque at standstill", tau, 1.5, 0.05);
    check("reported torque", send((can_cmd_t){.tau = 1.5f}).tau, 1.5, 0.06);
    check("no d current", P.id, 0, 0.5);

    double z = ready();
    drive((can_cmd_t){.q = 0.8f, .kp = 20, .kd = 0.4f}, 1.0);
    check("position", true_q(z), 0.8, 0.02);
    check("reported position", J.q, true_q(z), 0.002);
    P.tau_ext = 0.5 * P.enc_dir * J.cfg.joint_dir;              /* load: deflection = tau / kp */
    drive((can_cmd_t){.q = 0.8f, .kp = 20, .kd = 0.4f}, 1.0);
    check("stiffness", true_q(z), 0.8 + 0.5 / 20, 0.01);

    ready();
    drive((can_cmd_t){.tau = 5}, 0.004);                        /* peak current is bounded */
    check("current limit", hypot(P.id, P.iq) < I_PEAK * 1.15, 1, 0);

    z = ready();
    drive((can_cmd_t){.tau = 0.6f}, 1.5);                       /* runs into the soft stop at 2.0 */
    check("soft stop", true_q(z) < 2.15 && true_q(z) > 1.95, 1, 0);

    z = ready();
    P.vbat = 9.95;
    drive((can_cmd_t){.dq = 15, .kd = 0.5f}, 0.1);
    check("gait speed at low battery, rad/s", J.dq, 15, 1.2);
}

static void test_power_cycle(void)
{
    double z = ready();
    drive((can_cmd_t){.q = 1.1f, .kp = 20, .kd = 0.4f}, 1.0);
    joint_cfg_t saved = J.cfg;
    for (int k = -1; k <= 1; k++) {             /* folded within the +-24 deg window */
        P.th += P.enc_dir * J.cfg.joint_dir * (1.1 + 0.35 * k - true_q(z)) * GEAR_RATIO;
        P.w = 0;
        saved.q_boot = 1.1f;
        joint_init(&J, &saved);
        run(0.01);
        check("angle after power-up", J.q, true_q(z), 0.002);
    }
}

static void test_protection(void)
{
    ready();
    drive((can_cmd_t){.q = 0.5f, .kp = 20, .kd = 0.4f}, 0.5);
    run(0.2);                                   /* brain silent */
    check("lost link: damping, no stiffness", fabs(J.iq_ref) < 1 && J.state == ST_RUN, 1, 0);
    run(2.0);
    check("lost link: off", J.state == ST_IDLE && !O.enable, 1, 0);

    ready();
    P.bad_frames = 5;
    run(0.01);
    check("five bad frames are bridged", J.state, ST_RUN, 0);
    P.bad_frames = 1000;
    run(0.01);
    check("dead encoder", J.fault == F_ENCODER && !O.enable, 1, 0);
    P.bad_frames = 0;
    svc(SVC_ENABLE, 0);
    check("latched", J.state, ST_FAULT, 0);
    svc(SVC_CLEAR, 0);
    svc(SVC_ENABLE, 0);
    check("cleared", J.state, ST_RUN, 0);

    ready();
    P.vbat = 16.5;
    run(0.001);
    check("overvoltage", J.fault, F_OVERVOLT, 0);
    ready();
    P.vbat = 8.5;
    run(0.001);
    check("undervoltage", J.fault, F_UNDERVOLT, 0);
    ready();
    P.t_mot = 96;
    run(0.001);
    check("overheated motor", J.fault, F_TEMP, 0);
    ready();
    drive((can_cmd_t){0}, 0.01);                /* the bridge must be on for the current to flow */
    P.iq = 40;
    P.l = 1;                                    /* a current that does not decay */
    run(0.001);
    check("overcurrent", J.fault & F_OVERCURRENT, F_OVERCURRENT, 0);

    ready();
    P.locked = 1;
    drive((can_cmd_t){.tau = 2.4f}, 2);
    double hot = fabs(P.iq);
    J.heat = 0.9f * I_CONT * I_CONT;            /* after a long walk; skips a minute of simulation */
    drive((can_cmd_t){.tau = 2.4f}, 40);
    check("peak torque is allowed at first, A", hot, 2.4 / (GEAR_RATIO * MOTOR_KT), 0.7);
    check("then the thermal model limits it, A", fabs(P.iq) < 0.65 * hot, 1, 0);

    ready();
    uint8_t r[8];
    joint_can(&J, 3, CAN_ID_STOP, r, 0, r);
    run(0.001);
    check("emergency stop", J.state == ST_IDLE && !O.enable, 1, 0);
}

/* light behind the shutter at this travel, the same curve as in params.py */
static float light(double mm)
{
    static const float c[] = FOOT_LIGHT;
    double u = mm / (FOOT_TRAVEL * 1000) * (sizeof c / sizeof c[0] - 1);
    int i = (int)u < 15 ? (int)u : 15;
    return (float)(c[i] + (c[i + 1] - c[i]) * (u - i));
}

static uint8_t feel(joint_t *j, double level, double mm, double ambient, int ms)
{
    uint8_t d[8] = {0}, r[8];
    can_reply_t rep;
    cmd_pack(&(can_cmd_t){0}, d);
    for (int i = 0; i < ms; i++) {
        double noise = 0.002 * (i % 3 - 1);
        joint_foot(j, (float)(level * light(mm) + ambient + noise), (float)ambient);
    }
    joint_can(j, 1, CAN_ID_CMD + 1, d, 8, r);
    reply_unpack(r, &rep);
    return rep.foot;
}

static void test_foot(void)
{
    joint_t j;
    joint_cfg_t c = {.dir = 1, .joint_dir = 1};
    uint8_t r[8], d[8] = {SVC_FOOT};
    joint_init(&j, &c);
    check("no foot on this joint", feel(&j, 0.3, 0, 0, 100), 0, 0);
    joint_can(&j, 1, CAN_ID_SERVICE + 1, d, 8, r);
    check("the level at no load is taken", j.cfg.foot_level, 0.3, 0.003);
    feel(&j, 0.3, 0, 0, 100);
    for (double mm = 0; mm <= 2.01; mm += 0.25)
        check("travel, mm", foot_travel(feel(&j, 0.3, mm, 0.1, 20)) * 1000, mm, 0.12);
    check("a pressed foot stays known", feel(&j, 0.3, 2, 0, 5000) > 0, 1, 0);
    check("broken wire", feel(&j, 0, 0, 0, 30), 0, 0);
    check("comes back", foot_travel(feel(&j, 0.3, 1, 0, 60)) * 1000, 1, 0.12);
    check("sun in the sensor", feel(&j, 0.3, 1, 0.6, 30), 0, 0);
    feel(&j, 0.3, 0, 0, 100);
    for (double k = 1; k > 0.7; k -= 0.01)              /* dust: 30 % of the light in five minutes */
        feel(&j, 0.3 * k, 0, 0, 10000);
    check("dust is not a step", foot_travel(feel(&j, 0.3 * 0.7, 0, 0, 20)) * 1000, 0, 0.2);
    check("and a step is still felt", foot_travel(feel(&j, 0.3 * 0.7, 1, 0, 20)) * 1000, 1, 0.15);
    check("the sensor does not stop the joint", j.fault, 0, 0);
}

int main(void)
{
    test_foot();
    test_proto();
    test_encoder();
    test_calibration();
    test_control();
    test_power_cycle();
    test_protection();
    if (fails)
        printf("%d check(s) failed\n", fails);
    return fails != 0;
}
