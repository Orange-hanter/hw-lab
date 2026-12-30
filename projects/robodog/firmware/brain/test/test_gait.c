/* Kinematics and mode logic of gait.c; walking itself is tested in sim/run.py. */
#include <math.h>
#include <stdio.h>

#include "gait.h"
#include "robot_params.h"

static int fails;

static void check(const char *what, double got, double want, double tol)
{
    if (!(fabs(got - want) <= tol)) {
        fails++;
        printf("FAIL %s: got %g, want %g +- %g\n", what, got, want, tol);
    }
}

int main(void)
{
    for (float x = -0.08f; x <= 0.081f; x += 0.02f)
        for (float z = -0.21f; z <= -0.12f; z += 0.01f) {
            float h, k, xx, zz, j[2][2], x2, z2;
            check("reachable", leg_ik(x, z, &h, &k), 1, 0);
            leg_fk(h, k, &xx, &zz);
            check("ik/fk x", xx, x, 1e-5);
            check("ik/fk z", zz, z, 1e-5);
            leg_jac(h, k, j);
            leg_fk(h + 1e-3f, k, &x2, &z2);
            check("jacobian xh", (x2 - xx) / 1e-3, j[0][0], 2e-3);
            check("jacobian zh", (z2 - zz) / 1e-3, j[1][0], 2e-3);
            leg_fk(h, k + 1e-3f, &x2, &z2);
            check("jacobian xk", (x2 - xx) / 1e-3, j[0][1], 2e-3);
            check("jacobian zk", (z2 - zz) / 1e-3, j[1][1], 2e-3);
        }
    float h, k;
    check("too far is reported", leg_ik(0.0f, -0.30f, &h, &k), 0, 0);
    check("knee keeps off the straight leg", k, KNEE_MAX, 1e-6);

    dog_t d;
    dog_state_t s = {0};
    joint_cmd_t out[N_JOINTS];
    leg_ik(0.0f, -(STAND_H - FOOT_R), &h, &k);
    for (int i = 0; i < N_LEGS; i++) {
        s.q[2 * i] = h;
        s.q[2 * i + 1] = k;
    }
    dog_init(&d);
    dog_step(&d, &s, &(dog_cmd_t){0, 0, STAND_H}, 1.0f / CTRL_HZ, out);
    check("stands without a command", d.mode, DOG_STAND, 0);
    /* static load: knee torque = weight / 4 * horizontal distance from knee to foot */
    check("knee carries the weight", fabs(out[1].tau), ROBOT_MASS * GRAVITY / 4 * LINK1 * sinf(h), 0.02);
    check("hip is unloaded, foot under the hip", out[0].tau, 0, 0.02);
    dog_step(&d, &s, &(dog_cmd_t){0.3f, 0, STAND_H}, 1.0f / CTRL_HZ, out);
    check("walks on command", d.mode, DOG_TROT, 0);
    s.roll = 1.2f;
    dog_step(&d, &s, &(dog_cmd_t){0.3f, 0, STAND_H}, 1.0f / CTRL_HZ, out);
    s.roll = 0;
    dog_step(&d, &s, &(dog_cmd_t){0.3f, 0, STAND_H}, 1.0f / CTRL_HZ, out);
    check("a fall is latched", d.mode, DOG_FALLEN, 0);
    double stiff = 0;
    for (int i = 0; i < N_JOINTS; i++)
        stiff += out[i].kp + fabs(out[i].tau);
    check("limp after a fall", stiff, 0, 0);
    return fails != 0;
}
