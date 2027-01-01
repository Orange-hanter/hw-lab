#include "joint.h"

#include <math.h>
#include <string.h>

#include "robot_params.h"

#define PI_F        3.14159265f
#define TWO_PI      6.28318531f
#define DT          (1.0f / FAST_HZ)
#define DT_SLOW     ((float)SLOW_DIV / FAST_HZ)

#define L_PH        30e-6f      /* H, assumption: measure on the first motor */
#define CC_BW       3000.0f     /* rad/s */
#define MOD_MAX     0.90f       /* leaves the low-side sampling window open */
#define PLL_BW      600.0f      /* rad/s */

#define I_TRIP      26.0f       /* A, any phase */
#define V_OVER      16.0f
#define V_UNDER     9.0f
#define V_FOLD      9.9f        /* below this the torque folds back towards V_UNDER */
#define T_MOT_WARN  80.0f       /* PETG housing: keep the stator below its softening point */
#define T_MOT_TRIP  95.0f
#define T_FET_TRIP  100.0f
#define HEAT_TAU    120.0f      /* s, stator time constant, assumption, see docs/calculations.md */

#define CMD_TIMEOUT (FAST_HZ / 20)      /* 50 ms without a command: damping only */
#define CMD_DEAD    (FAST_HZ * 2)       /* 2 s: switch off */
#define KD_LOST     0.15f
#define K_STOP      30.0f       /* N*m/rad behind a soft stop */
#define ENC_BAD_MAX 10
#define ENC_JUMP    1200        /* counts per fast tick, 9000 rad/s: impossible, so a bad frame */

#define FOOT_LIGHT_MIN 0.08f    /* of the supply: half of the weakest sensor in docs/calculations.md */

#define CAL_I       6.0f        /* A */
#define CAL_RAMP    (FAST_HZ / 4)
#define CAL_SWEEP   FAST_HZ             /* one electrical turn forward, then back */
#define CAL_END     (CAL_RAMP + 2 * CAL_SWEEP)

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static float wrap(float a)      /* to -pi..pi */
{
    a = fmodf(a + PI_F, TWO_PI);
    return a < 0.0f ? a + PI_F : a - PI_F;
}

static void trip(joint_t *j, uint8_t f)
{
    j->fault |= f;
    j->state = ST_FAULT;
}

void joint_init(joint_t *j, const joint_cfg_t *cfg)
{
    memset(j, 0, sizeof *j);
    j->cfg = *cfg;
    j->cmd_age = CMD_DEAD;
    foot_init(&j->foot, cfg->foot_level);
    cc_tune(&j->cc, MOTOR_R_PH, L_PH, CC_BW);
}

/* joint angle from the unwrapped motor angle */
static float joint_angle(const joint_t *j, float th)
{
    return (float)j->cfg.joint_dir * (th - j->cfg.zero) / GEAR_RATIO;
}

static void encoder(joint_t *j, uint32_t frame)
{
    uint16_t raw;
    bool ok = mt6701_decode(frame, &raw);
    int32_t step = ok ? (int32_t)raw - (int32_t)j->enc_raw : 0;
    if (step > 8192)
        step -= 16384;
    else if (step < -8192)
        step += 16384;
    if (ok && j->enc_seen && (step > ENC_JUMP || step < -ENC_JUMP) && j->enc_bad < ENC_BAD_MAX)
        ok = false;
    if (!ok) {
        if (j->enc_bad < 255)
            j->enc_bad++;
        if (j->enc_bad >= ENC_BAD_MAX)
            trip(j, F_ENCODER);
        j->pll_th += j->pll_w * DT;     /* coast on the estimate */
        j->th_m = j->pll_th;
        return;
    }
    if (!j->enc_seen) {
        /* one encoder on the motor: 7.5 turns per joint turn, so 48 deg of the joint look alike.
         * The robot is switched on folded against the mechanical stops; take the turn nearest to that pose. */
        float th = (float)raw * (TWO_PI / 16384.0f);
        float boot = j->cfg.zero + (float)j->cfg.joint_dir * j->cfg.q_boot * GEAR_RATIO;
        j->turns = (int32_t)lroundf((boot - th) / TWO_PI);
        j->enc_seen = true;
        j->pll_th = th + (float)j->turns * TWO_PI;
    } else if ((int32_t)raw - (int32_t)j->enc_raw > 8192) {
        j->turns--;
    } else if ((int32_t)raw - (int32_t)j->enc_raw < -8192) {
        j->turns++;
    }
    j->enc_bad = 0;
    j->enc_raw = raw;
    j->th_m = (float)raw * (TWO_PI / 16384.0f) + (float)j->turns * TWO_PI;
    float e = j->th_m - j->pll_th;      /* critically damped second-order tracking loop */
    j->pll_th += (j->pll_w + 2.0f * PLL_BW * e) * DT;
    j->pll_w += PLL_BW * PLL_BW * e * DT;
}

static void protect(joint_t *j, const joint_meas_t *m)
{
    float imax = fmaxf(fabsf(m->ia), fmaxf(fabsf(m->ib), fabsf(m->ic)));
    j->oc_count = imax > I_TRIP ? (uint8_t)(j->oc_count + 1) : 0;
    if (j->oc_count >= 2)
        trip(j, F_OVERCURRENT);
    if (m->vbat > V_OVER)
        trip(j, F_OVERVOLT);
    if (m->vbat < V_UNDER && j->state != ST_IDLE)
        trip(j, F_UNDERVOLT);
    if (m->t_mot > T_MOT_TRIP || m->t_fet > T_FET_TRIP)
        trip(j, F_TEMP);
    j->t_mot = m->t_mot;
}

static void impedance(joint_t *j, const joint_meas_t *m)
{
    can_cmd_t c = j->cmd;
    if (j->cmd_age > CMD_DEAD) {
        j->state = ST_IDLE;
        return;
    }
    if (j->cmd_age > CMD_TIMEOUT)
        c = (can_cmd_t){.kd = KD_LOST};
    float tau = c.tau + c.kp * (c.q - j->q) + c.kd * (c.dq - j->dq);
    if (j->q < j->cfg.q_min)
        tau = fmaxf(tau, K_STOP * (j->cfg.q_min - j->q) - 0.3f * j->dq);
    else if (j->q > j->cfg.q_max)
        tau = fminf(tau, K_STOP * (j->cfg.q_max - j->q) - 0.3f * j->dq);
    /* gear loss: the motor adds it when it drives and is helped by it when it is driven */
    float eff = tau * j->dq >= 0.0f ? GEAR_EFF : 1.0f / GEAR_EFF;
    if (fabsf(j->dq) < 0.3f)
        eff = 1.0f;
    float iq = tau / (GEAR_RATIO * MOTOR_KT * eff);

    float lim = I_PEAK;
    j->heat += (j->i.q * j->i.q - j->heat) * (DT_SLOW / HEAT_TAU);
    float over = j->heat / (I_CONT * I_CONT);
    if (over > 1.0f)                    /* 1.0 -> 1.3 of the allowed heat: down to the continuous current */
        lim = fmaxf(I_CONT, I_PEAK - (over - 1.0f) / 0.3f * (I_PEAK - I_CONT));
    lim *= clampf((T_MOT_TRIP - m->t_mot) / (T_MOT_TRIP - T_MOT_WARN), 0.0f, 1.0f);
    lim *= clampf((m->vbat - V_UNDER) / (V_FOLD - V_UNDER), 0.0f, 1.0f);
    iq = clampf(iq, -lim, lim);
    /* encoder direction and electrical direction may differ; joint_dir is on top of that */
    j->iq_ref = iq * (float)j->cfg.joint_dir * (float)j->cfg.dir;
}

/* Turn the current vector by one electrical turn and back; the rotor follows. The difference between
 * the two passes (friction) cancels in the mean. Returns the angle of the vector, sets *i. */
static float calibrate(joint_t *j, float *i)
{
    uint32_t t = j->cal_tick++;
    *i = CAL_I * clampf((float)t / CAL_RAMP, 0.0f, 1.0f);
    if (t < CAL_RAMP)
        return 0.0f;
    t -= CAL_RAMP;
    if (t == 0) {
        j->cal_start = j->th_m;
        j->cal_sin = j->cal_cos = 0.0f;
        j->cfg.dir = 0;
    }
    bool back = t >= CAL_SWEEP;
    float a = TWO_PI * (back ? 2.0f - (float)t / CAL_SWEEP : (float)t / CAL_SWEEP);
    if (t == CAL_SWEEP) {               /* far end: direction and size of the move */
        float moved = (j->th_m - j->cal_start) * (float)POLE_PAIRS;
        if (fabsf(fabsf(moved) - TWO_PI) > 1.0f) {
            trip(j, F_CALIB);           /* blocked leg, wrong pole count, lost phase */
            return 0.0f;
        }
        j->cfg.dir = moved > 0.0f ? 1 : -1;
        j->cal_sin = j->cal_cos = 0.0f;
    }
    if (back) {                         /* average on the way back ... */
        float e = a - (float)(j->cfg.dir * POLE_PAIRS) * j->th_m;
        j->cal_sin += sinf(e);
        j->cal_cos += cosf(e);
    }
    if (t + 1 >= 2 * CAL_SWEEP) {
        j->cfg.elec_offset = atan2f(j->cal_sin, j->cal_cos);
        j->cfg.calibrated = true;
        j->fault &= (uint8_t)~F_NOT_CALIBRATED;
        j->state = ST_IDLE;
    }
    return a;
}

void joint_foot(joint_t *j, float lit, float dark)
{
    j->foot_light = lit - dark;
    foot_sample(&j->foot, lit, dark);
}

void joint_fast(joint_t *j, const joint_meas_t *m, joint_pwm_t *out)
{
    if (j->cmd_age <= CMD_DEAD)
        j->cmd_age++;
    encoder(j, m->enc_frame);
    j->q = joint_angle(j, j->th_m);
    j->dq = (float)j->cfg.joint_dir * j->pll_w / GEAR_RATIO;
    protect(j, m);
    if (j->tick++ % SLOW_DIV == 0 && j->state == ST_RUN)
        impedance(j, m);

    dq_t ref = {0.0f, 0.0f};
    float th = 0.0f, we = 0.0f;
    if (j->state == ST_RUN) {
        we = (float)(j->cfg.dir * POLE_PAIRS) * j->pll_w;
        th = (float)(j->cfg.dir * POLE_PAIRS) * j->th_m + j->cfg.elec_offset;
        ref.q = j->iq_ref;
    } else if (j->state == ST_CALIB) {
        th = calibrate(j, &ref.d);
    }
    float s = sinf(wrap(th)), c = cosf(wrap(th));
    j->i = park(m->ia, m->ib, m->ic, s, c);
    out->enable = j->state == ST_RUN || j->state == ST_CALIB;
    if (!out->enable) {
        j->cc.int_d = j->cc.int_q = 0.0f;
        j->iq_ref = 0.0f;
        out->duty[0] = out->duty[1] = out->duty[2] = 0.0f;
        return;
    }
    float vmax = MOD_MAX * m->vbat / 1.7320508f;
    dq_t v = cc_step(&j->cc, ref, j->i, we, L_PH, MOTOR_FLUX, vmax, DT);
    svm(v, s, c, m->vbat, out->duty);
}

static void service(joint_t *j, uint8_t op, float arg)
{
    switch (op) {
    case SVC_ENABLE:
        if (j->state != ST_IDLE)
            break;
        if (!j->cfg.calibrated || !j->cfg.zeroed) {
            j->fault |= F_NOT_CALIBRATED;
            break;
        }
        j->cmd = (can_cmd_t){.kd = KD_LOST};
        j->cmd_age = 0;
        j->iq_ref = 0.0f;
        j->state = ST_RUN;
        break;
    case SVC_DISABLE:
        if (j->state != ST_FAULT)
            j->state = ST_IDLE;
        break;
    case SVC_CLEAR:
        j->fault = 0;
        j->enc_bad = 0;
        if (j->state == ST_FAULT)
            j->state = ST_IDLE;
        break;
    case SVC_ZERO:
        if (j->state != ST_IDLE || !j->enc_seen || !(fabsf(arg) < P_MAX))
            break;
        j->cfg.zero = j->th_m - (float)j->cfg.joint_dir * arg * GEAR_RATIO;
        j->cfg.zeroed = true;
        break;
    case SVC_CALIBRATE:
        if (j->state == ST_IDLE) {
            j->cal_tick = 0;
            j->state = ST_CALIB;
        }
        break;
    case SVC_FOOT:
        if (j->state != ST_IDLE || !(j->foot_light > FOOT_LIGHT_MIN))
            break;
        j->cfg.foot_level = j->foot_light;
        foot_init(&j->foot, j->foot_light);
        break;
    default:                            /* SVC_SAVE belongs to the port */
        break;
    }
}

bool joint_can(joint_t *j, uint8_t node, uint32_t id, const uint8_t *data, uint8_t len, uint8_t reply[8])
{
    if (id == CAN_ID_STOP) {
        if (j->state != ST_FAULT)
            j->state = ST_IDLE;
        return false;
    }
    if (id == CAN_ID_CMD + node && len == 8) {
        cmd_unpack(data, &j->cmd);
        if (j->state == ST_RUN)
            j->cmd_age = 0;
    } else if (id == CAN_ID_SERVICE + node && len == 8) {
        float arg;
        memcpy(&arg, data + 4, 4);
        service(j, data[0], arg);
    } else {
        return false;
    }
    can_reply_t r = {.q = j->q, .dq = j->dq, .temp = j->t_mot, .fault = j->fault, .state = (uint8_t)j->state, .foot = foot_code(&j->foot),
                     .tau = j->i.q * (float)(j->cfg.joint_dir * j->cfg.dir) * MOTOR_KT * GEAR_RATIO};
    reply_pack(&r, reply);
    return true;
}
