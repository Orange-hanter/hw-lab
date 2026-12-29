#include "pt100.h"

#define A 3.9083e-3f
#define B (-5.775e-7f)
#define C (-4.183e-12f)

float pt100_ohms(float t)
{
    float r = 1.0f + t * (A + t * B);
    if (t < 0.0f)
        r += C * (t - 100.0f) * t * t * t;
    return 100.0f * r;
}

float pt100_temp(float ohms)
{
    float t = (ohms / 100.0f - 1.0f) / A;
    for (int i = 0; i < 6; i++) {               /* Newton; the C term is negligible in the slope */
        float slope = 100.0f * (A + 2.0f * B * t);
        t -= (pt100_ohms(t) - ohms) / slope;
    }
    return t;
}
