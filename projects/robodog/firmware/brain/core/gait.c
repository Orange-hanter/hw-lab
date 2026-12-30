#include "gait.h"

#include <math.h>

#include "robot_params.h"

#define PI_F 3.14159265f

static const float LEG_X[N_LEGS] = {HIP_X, HIP_X, -HIP_X, -HIP_X};
static const float LEG_Y[N_LEGS] = {HIP_Y, -HIP_Y, HIP_Y, -HIP_Y};

/* No abduction joint: with two feet down the body cannot yaw unless the feet slip sideways.
 * As on a tracked vehicle, both sides are driven at different speeds. A foot at (x, y) slips with
 * (-w*y + u, w*x); its friction moment is zero at w = u*y/(x^2 + y^2), so u = w*(x^2 + y^2)/y.
 * Feet are moved towards the middle of the body while turning: smaller x, less slip. */
#define TURN_X      0.065f      /* m, how far the feet move inwards; falls begin at 0.08 */
#define TURN_WZ     0.5f        /* rad/s at which they are fully in */
#define SKID(x, y)  (((x) * (x) + (y) * (y)) / (y))

/* gait */
#define T_CYCLE     0.22f       /* s */
#define T_SWING     (0.5f * T_CYCLE)
#define SWING_H     0.040f      /* foot lift, m */
#define TOUCHDOWN   0.005f      /* aim below the ground line so that contact is certain */
#define V_MAX       0.8f
#define WZ_MAX      0.8f
#define V_NO_TURN   0.7f        /* m/s at which turning is no longer accepted */
#define ACC_X       1.0f        /* command ramps */
#define ACC_WZ      4.0f
#define IDLE_STOP   0.4f

/* body feedback */
#define K_Z         600.0f      /* N/m */
#define D_Z         40.0f
#define K_VX        18.0f       /* N per m/s */
#define KI_VX       15.0f       /* N per m/s*s */
#define FX_INT_MAX  6.0f
#define K_PITCH     16.0f       /* N*m/rad */
#define D_PITCH     1.5f
#define K_ROLL      24.0f
#define D_ROLL      0.52f
#define K_YAW       2.0f        /* share of the yaw rate error added to the command */
#define K_SKID      85.0f       /* N per m/s of foot slip */
#define MU_SKID     0.8f        /* turning forces the feet to slip on purpose */
#define MU          0.45f       /* friction the controller relies on */
#define T_EST       0.03f       /* s, body speed filter */
#define EST_SKIP    0.07f       /* share of stance after touchdown that is not used for speed */
#define T_SLOPE     0.25f       /* s, ground slope filter */
#define SLOPE_MAX   0.30f
#define K_FOOTSTEP  0.05f       /* s, capture-point style correction */

/* joint gains sent to the boards */
#define KP_SWING    17.0f
#define KD_SWING    0.38f
#define KD_STANCE   0.13f
#define TILT_FALL   0.9f

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }
static float ramp(float v, float to, float step) { return v + clampf(to - v, -step, step); }

void leg_fk(float hip, float knee, float *x, float *z)
{
    *x = -(LINK1 * sinf(hip) + LINK2 * sinf(hip + knee));
    *z = -(LINK1 * cosf(hip) + LINK2 * cosf(hip + knee));
}

void leg_jac(float hip, float knee, float j[2][2])
{
    float c12 = LINK2 * cosf(hip + knee), s12 = LINK2 * sinf(hip + knee);
    j[0][0] = -LINK1 * cosf(hip) - c12;
    j[0][1] = -c12;
    j[1][0] = LINK1 * sinf(hip) + s12;
    j[1][1] = s12;
}

bool leg_ik(float x, float z, float *hip, float *knee)
{
    float r2 = x * x + z * z;
    float c = (r2 - LINK1 * LINK1 - LINK2 * LINK2) / (2.0f * LINK1 * LINK2);
    float k = -acosf(clampf(c, -1.0f, 1.0f));
    float kc = clampf(k, KNEE_MIN, KNEE_MAX);
    float h = atan2f(-x, -z) - atan2f(LINK2 * sinf(kc), LINK1 + LINK2 * cosf(kc));
    float hc = clampf(h, HIP_MIN, HIP_MAX);
    *hip = hc;
    *knee = kc;
    return fabsf(kc - k) < 1e-6f && fabsf(hc - h) < 1e-6f && fabsf(c) <= 1.0f;
}

void dog_init(dog_t *d)
{
    *d = (dog_t){.mode = DOG_STAND, .height = STAND_H};
    for (int i = 0; i < N_LEGS; i++)
        d->stance[i] = true;
}

static bool swing_leg(int leg, float phase)     /* diagonal pairs FL+RR, FR+RL */
{
    return (leg == 0 || leg == 3) == (phase < 0.5f);
}

static void update_mode(dog_t *d, const dog_state_t *s, const dog_cmd_t *cmd, float dt)
{
    if (fabsf(s->roll) > TILT_FALL || fabsf(s->pitch) > TILT_FALL)
        d->mode = DOG_FALLEN;           /* left only through dog_init() */
    bool go = fabsf(cmd->vx) > 0.02f || fabsf(cmd->wz) > 0.05f;
    d->idle = go ? 0.0f : d->idle + dt;
    if (d->mode == DOG_STAND && go) {
        d->mode = DOG_TROT;
        d->phase = 0.0f;
        d->v_est = 0.0f;
        d->fx_int = 0.0f;
    }
    d->vx = ramp(d->vx, clampf(cmd->vx, -V_MAX, V_MAX), ACC_X * dt);
    /* long strides and tucked feet do not go together: the faster it walks, the wider it turns */
    float wz_max = WZ_MAX * clampf(1.0f - fabsf(d->vx) / V_NO_TURN, 0.0f, 1.0f);
    d->wz = ramp(d->wz, clampf(cmd->wz, -wz_max, wz_max), ACC_WZ * dt);
    d->height = ramp(d->height, clampf(cmd->height, 0.12f, 0.21f), 0.15f * dt);
}

void dog_step(dog_t *d, const dog_state_t *s, const dog_cmd_t *cmd, float dt, joint_cmd_t out[N_JOINTS])
{
    float px[N_LEGS], pz[N_LEGS], jac[N_LEGS][2][2];
    int n = 0;
    float v_sum = 0, h_sum = 0, vz_sum = 0, sx2 = 0, sy2 = 0, front = 0, rear = 0;

    update_mode(d, s, cmd, dt);
    if (d->mode == DOG_FALLEN) {        /* limp but damped */
        for (int j = 0; j < N_JOINTS; j++)
            out[j] = (joint_cmd_t){.q = s->q[j], .kd = 0.15f};
        return;
    }
    if (d->mode == DOG_TROT) {
        float before = d->phase;
        d->phase += dt / T_CYCLE;
        bool half = (before < 0.5f) != (d->phase < 0.5f);
        if (d->phase >= 1.0f) {
            d->phase -= 1.0f;
            half = true;
        }
        if (half && d->idle > IDLE_STOP && fabsf(d->vx) < 0.02f && fabsf(d->v_est) < 0.12f)
            d->mode = DOG_STAND;
    }

    for (int i = 0; i < N_LEGS; i++) {
        bool was = d->stance[i];
        leg_fk(s->q[2 * i], s->q[2 * i + 1], &px[i], &pz[i]);
        leg_jac(s->q[2 * i], s->q[2 * i + 1], jac[i]);
        d->stance[i] = d->mode == DOG_STAND || !swing_leg(i, d->phase);
        if (was && !d->stance[i]) {
            d->lift_x[i] = px[i];
            d->lift_z[i] = pz[i];
        }
        if (!d->stance[i])
            continue;
        float vx = jac[i][0][0] * s->dq[2 * i] + jac[i][0][1] * s->dq[2 * i + 1];
        float vz = jac[i][1][0] * s->dq[2 * i] + jac[i][1][1] * s->dq[2 * i + 1];
        /* the foot rolls on its radius: body velocity = foot centre velocity - relative velocity - w x r */
        float roll = FOOT_R * (s->wy + s->dq[2 * i] + s->dq[2 * i + 1]);
        v_sum += roll - vx - s->wy * pz[i] + s->wz * LEG_Y[i];
        /* height of the body centre over the foot, small-angle attitude */
        h_sum += -pz[i] + s->pitch * (LEG_X[i] + px[i]) - s->roll * LEG_Y[i];
        vz_sum += -vz + s->wy * (LEG_X[i] + px[i]) - s->wx * LEG_Y[i];
        *(LEG_X[i] > 0.0f ? &front : &rear) += pz[i] - s->pitch * (LEG_X[i] + px[i]) + s->roll * LEG_Y[i];
        sx2 += (LEG_X[i] + px[i]) * (LEG_X[i] + px[i]);
        sy2 += LEG_Y[i] * LEG_Y[i];
        n++;
    }
    float u = d->phase < 0.5f ? 2.0f * d->phase : 2.0f * d->phase - 1.0f;       /* 0..1 through a half cycle */
    if (d->mode == DOG_STAND || u > EST_SKIP)
        d->v_est += (v_sum / (float)n - d->v_est) * clampf(dt / T_EST, 0.0f, 1.0f);
    /* half of the stance feet are in front; the body follows the ground, so that no foot lands early */
    if (d->mode == DOG_TROT && u > 0.4f)
        d->slope = clampf(d->slope + ((rear - front) / (HIP_X * (float)n) - d->slope) * dt / T_SLOPE,
                          -SLOPE_MAX, SLOPE_MAX);

    float fz = ROBOT_MASS * GRAVITY + K_Z * (d->height - h_sum / (float)n - FOOT_R) - D_Z * vz_sum / (float)n;
    if (d->mode == DOG_TROT)
        d->fx_int = clampf(d->fx_int + KI_VX * (d->vx - d->v_est) * dt, -FX_INT_MAX, FX_INT_MAX);
    float fx = K_VX * (d->vx - d->v_est) + d->fx_int;
    float tilt = s->pitch - d->slope;
    float my = -K_PITCH * tilt - D_PITCH * s->wy;
    float mx = -K_ROLL * s->roll - D_ROLL * s->wx;
    float wz = d->wz + clampf(K_YAW * (d->wz - s->wz), -WZ_MAX, WZ_MAX);
    bool turning = d->mode == DOG_TROT && fabsf(d->wz) > 0.02f;
    float tuck = turning ? TURN_X * clampf(fabsf(d->wz) / TURN_WZ, 0.0f, 1.0f) : 0.0f;
    float foot_x = HIP_X - tuck;

    for (int i = 0; i < N_LEGS; i++) {
        joint_cmd_t *hip = &out[2 * i], *knee = &out[2 * i + 1];
        if (d->stance[i]) {
            float lz = clampf(fz / (float)n - my * (LEG_X[i] + px[i]) / sx2 + mx * LEG_Y[i] / sy2, 0.0f,
                              1.2f * ROBOT_MASS * GRAVITY);
            float lx = clampf(fx / (float)n, -MU * lz, MU * lz);
            if (turning) {
                float v_foot = jac[i][0][0] * s->dq[2 * i] + jac[i][0][1] * s->dq[2 * i + 1];
                float v_want = -(d->v_est - wz * SKID(foot_x, LEG_Y[i]));
                lx = clampf(lx - K_SKID * (v_want - v_foot), -MU_SKID * lz, MU_SKID * lz);
            }
            if (d->mode == DOG_STAND)           /* hold the feet under the hips */
                lx = clampf(lx + 60.0f * px[i], -MU * lz, MU * lz);
            /* tilt the force from the world into the body frame; the leg pushes with -f */
            float bx = lx - lz * s->pitch, bz = lz + lx * s->pitch;
            *hip = (joint_cmd_t){.q = s->q[2 * i], .kd = KD_STANCE,
                                 .tau = -(jac[i][0][0] * bx + jac[i][1][0] * bz)};
            *knee = (joint_cmd_t){.q = s->q[2 * i + 1], .kd = KD_STANCE,
                                  .tau = -(jac[i][0][1] * bx + jac[i][1][1] * bz)};
            continue;
        }
        float skid = turning ? wz * SKID(foot_x, LEG_Y[i]) : 0.0f;
        float v_leg = d->vx - skid, v_now = d->v_est - skid;
        float x_td = clampf(0.5f * T_SWING * v_now + K_FOOTSTEP * (v_now - v_leg), -0.09f, 0.09f);
        x_td += LEG_X[i] > 0.0f ? -tuck : tuck;
        float z_td = -(d->height - FOOT_R) - TOUCHDOWN + tilt * LEG_X[i] - s->roll * LEG_Y[i];
        float c = 0.5f - 0.5f * cosf(PI_F * u), dc = 0.5f * PI_F * sinf(PI_F * u) / T_SWING;
        float b = 0.5f - 0.5f * cosf(2.0f * PI_F * u), db = PI_F * sinf(2.0f * PI_F * u) / T_SWING;
        float x = d->lift_x[i] + (x_td - d->lift_x[i]) * c, vx = (x_td - d->lift_x[i]) * dc;
        float z = d->lift_z[i] + (z_td - d->lift_z[i]) * c + SWING_H * b;
        float vz = (z_td - d->lift_z[i]) * dc + SWING_H * db;
        float qh, qk, j[2][2];
        leg_ik(x, z, &qh, &qk);
        leg_jac(qh, qk, j);
        float det = j[0][0] * j[1][1] - j[0][1] * j[1][0];
        float dh = 0.0f, dk = 0.0f;
        if (fabsf(det) > 1e-3f) {
            dh = (j[1][1] * vx - j[0][1] * vz) / det;
            dk = (-j[1][0] * vx + j[0][0] * vz) / det;
        }
        *hip = (joint_cmd_t){.q = qh, .dq = clampf(dh, -15.0f, 15.0f), .kp = KP_SWING, .kd = KD_SWING};
        *knee = (joint_cmd_t){.q = qk, .dq = clampf(dk, -15.0f, 15.0f), .kp = KP_SWING, .kd = KD_SWING};
    }
}
