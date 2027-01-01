#include "foot.h"

#include "robot_params.h"

#define N_CURVE     ((int)(sizeof CURVE / sizeof CURVE[0]))
#define AMBIENT_MAX 0.5f        /* daylight takes half of the range: the reading is not trusted */
#define LIGHT_LOST  (0.4f * CURVE[N_CURVE - 1])     /* darker than behind the shutter: dead LED, broken wire */
#define LIGHT_HIGH  1.25f       /* brighter than an open sensor by more than heat explains: no shutter, short */
#define DEBOUNCE    20          /* ms */
#define T_TRAVEL    1.5f        /* ms, filter */
#define T_FREE      4000.0f     /* ms, how fast the level at no load is followed */
#define DRIFT       0.4f        /* share the level may drift from the stored one */
#define FOLLOW_MM   0.25f       /* the level is followed only below this travel, under the contact threshold */

static const float CURVE[] = FOOT_LIGHT;            /* light at equal steps of travel, 1 = no load */

static float clampf(float v, float lo, float hi) { return v < lo ? lo : v > hi ? hi : v; }

static float travel_of(float share)
{
    float step = FOOT_TRAVEL * 1000.0f / (float)(N_CURVE - 1);
    if (share >= CURVE[0])
        return 0.0f;
    for (int i = 1; i < N_CURVE; i++)
        if (share > CURVE[i])
            return step * ((float)i - (share - CURVE[i]) / (CURVE[i - 1] - CURVE[i]));
    return FOOT_TRAVEL * 1000.0f;
}

void foot_init(foot_t *f, float level)
{
    *f = (foot_t){.level = level, .free = level};
}

void foot_sample(foot_t *f, float lit, float dark)
{
    if (!(f->level > 0.0f))
        return;
    float share = (lit - dark) / f->free;
    bool good = dark < AMBIENT_MAX && share > LIGHT_LOST && share < LIGHT_HIGH;
    f->count = good == f->ok ? 0 : (uint8_t)(f->count + 1);
    if (f->count >= DEBOUNCE) {
        f->ok = good;
        f->count = 0;
    }
    if (!good)
        return;
    f->travel += (travel_of(share) - f->travel) / T_TRAVEL;
    if (f->ok && f->travel < FOLLOW_MM)
        f->free = clampf(f->free + (lit - dark - f->free) / T_FREE, (1.0f - DRIFT) * f->level, (1.0f + DRIFT) * f->level);
}

uint8_t foot_code(const foot_t *f)
{
    if (!f->ok)
        return 0;
    return (uint8_t)(1.5f + 62.0f * clampf(f->travel / (FOOT_TRAVEL * 1000.0f), 0.0f, 1.0f));
}
