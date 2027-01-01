/* Trot and stand controller for the 8-DOF robodog. No OS or register access: the same file is
 * compiled into the brain firmware and into the simulator (sim/run.py). SI units, radians.
 *
 * Legs FL FR RL RR; joint 2*leg = hip, 2*leg+1 = knee. Body frame: x forward, y left, z up.
 * hip 0 = thigh straight down, + = knee backwards; knee 0 = straight leg, always negative.
 */
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum { N_LEGS = 4, N_JOINTS = 8 };

typedef struct {
    float roll, pitch;          /* rad, from the IMU filter */
    float wx, wy, wz;           /* rad/s, body frame */
    float q[N_JOINTS], dq[N_JOINTS];
    float foot[N_LEGS];         /* travel of the spring cap, m; negative = not known, the leg goes by the schedule */
} dog_state_t;

typedef struct {
    float vx, wz, height;       /* m/s, rad/s, hip axis above ground, m */
} dog_cmd_t;

/* one joint command, executed by the joint board: tau_ff + kp*(q - q_meas) + kd*(dq - dq_meas) */
typedef struct {
    float q, dq, kp, kd, tau;
} joint_cmd_t;

typedef struct {
    bool down;                  /* on the ground as far as the sensor can tell */
    bool lifted;                /* has been in the air since the swing began */
    bool touched;               /* met the ground during this half cycle */
    bool odd;                   /* the sensor said something impossible during this step */
    uint8_t bad;                /* steps in a row with impossible readings; from FOOT_BAD on the sensor is ignored */
    uint8_t off;                /* ticks without contact */
    float load;                 /* N asked from this leg in the last step; a leg that is asked for nothing may hang */
} foot_state_t;

typedef enum { DOG_STAND, DOG_TROT, DOG_FALLEN } dog_mode_t;

typedef struct {
    dog_mode_t mode;
    float phase;                /* 0..1, legs FL+RR swing in the first half */
    float vx, wz, height;       /* rate-limited command */
    float v_est;                /* body speed from stance legs */
    float slope;                /* rad, ground under the feet, + = downhill, same sign as pitch */
    float fx_int;               /* N, integral of the speed error (slope, drag) */
    float idle;                 /* s since the last non-zero command */
    float air;                  /* s since any foot was on the ground, 0 if a sensor does not work */
    float lift_x[N_LEGS], lift_z[N_LEGS];       /* foot at lift-off, hip frame */
    bool stance[N_LEGS];        /* the leg pushes or looks for the ground, otherwise it swings */
    bool sched[N_LEGS];         /* stance by the schedule */
    foot_state_t feet[N_LEGS];
} dog_t;

void dog_init(dog_t *d);
void dog_step(dog_t *d, const dog_state_t *s, const dog_cmd_t *cmd, float dt, joint_cmd_t out[N_JOINTS]);

/* sagittal leg kinematics, hip frame */
void leg_fk(float hip, float knee, float *x, float *z);
bool leg_ik(float x, float z, float *hip, float *knee);   /* false: target clamped to the workspace */
void leg_jac(float hip, float knee, float j[2][2]);       /* d(x,z)/d(hip,knee) */
