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

#define DT (1.0f / CTRL_HZ)
enum { AIR, GROUND, NONE };

/* Runs the gait with the legs frozen in the standing pose; foot[] tells what the sensors say. */
static void walk(dog_t *d, dog_state_t *s, const int foot[N_LEGS], int ticks, joint_cmd_t out[N_JOINTS])
{
    for (int t = 0; t < ticks; t++) {
        for (int i = 0; i < N_LEGS; i++)
            s->foot[i] = foot[i] == NONE ? -1.0f : foot[i] == AIR ? 0.0f : FOOT_TRAVEL;
        dog_step(d, s, &(dog_cmd_t){0.3f, 0, STAND_H}, DT, out);
    }
}

static void test_feet(dog_state_t s)
{
    dog_t d;
    joint_cmd_t out[N_JOINTS];
    const int ground[N_LEGS] = {GROUND, GROUND, GROUND, GROUND}, air[N_LEGS] = {AIR, AIR, AIR, AIR};
    const int all_but_fl[N_LEGS] = {AIR, GROUND, GROUND, GROUND};

    dog_init(&d);
    walk(&d, &s, ground, 2, out);
    check("walks on the ground", d.mode, DOG_TROT, 0);
    walk(&d, &s, air, CTRL_HZ / 2, out);
    check("stops in the hands", d.mode, DOG_STAND, 0);
    double push = 0;
    for (int i = 0; i < N_JOINTS; i++)
        push = fmax(push, fabs(out[i].tau));
    check("legs do not kick in the hands", push < 0.7, 1, 0);
    walk(&d, &s, ground, 2, out);
    check("walks on when put down", d.mode, DOG_TROT, 0);

    /* FL swings in the first half cycle; it lifts off and meets a step at 70 % of the swing */
    dog_init(&d);
    walk(&d, &s, all_but_fl, 1, out);
    while (d.phase < 0.35f)
        walk(&d, &s, all_but_fl, 1, out);
    check("swings until the ground is felt", out[0].kp > 1, 1, 0);
    walk(&d, &s, ground, 1, out);
    check("early contact ends the swing", d.stance[0] && !d.sched[0], 1, 0);
    check("and the leg pushes", out[0].kp, 0, 0);

    /* a sensor that is stuck loses its say after three steps and does not disturb the rest */
    dog_init(&d);
    walk(&d, &s, all_but_fl, CTRL_HZ, out);
    check("dead sensor is found", d.feet[0].bad >= 3, 1, 0);
    while (d.phase < 0.75f || d.phase > 0.8f)
        walk(&d, &s, all_but_fl, 1, out);
    check("its leg goes by the schedule", fabs(out[1].tau) > 0.5 && out[1].kp < 1, 1, 0);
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
    dog_state_t s = {.foot = {-1, -1, -1, -1}};
    joint_cmd_t out[N_JOINTS];
    leg_ik(0.0f, -(STAND_H - FOOT_R), &h, &k);
    for (int i = 0; i < N_LEGS; i++) {
        s.q[2 * i] = h;
        s.q[2 * i + 1] = k;
    }
    test_feet(s);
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
