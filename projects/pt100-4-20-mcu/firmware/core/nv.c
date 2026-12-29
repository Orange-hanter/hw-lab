#include "nv.h"
#include "hal.h"

#define MAGIC 0x50543031u       /* "PT01": bump when cfg_t changes */
#define WORDS (sizeof(cfg_t) / 4)

static uint32_t crc32(const uint32_t *w, unsigned n)
{
    uint32_t c = ~0u;
    while (n--) {
        c ^= *w++;
        for (int i = 0; i < 32; i++)
            c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0);
    }
    return ~c;
}

void cfg_default(cfg_t *c)
{
    *c = (cfg_t){.r_gain = 1.0f, .i_k = 25.1004f,      /* 100 * 2.5 V / (3 * 3.32k) */
                 .t_lo = -50.0f, .t_hi = 150.0f, .alarm_ma = 3.5f, .t_ref = 25.0f};
    cfg_seal(c);
}

void cfg_seal(cfg_t *c)
{
    c->magic = MAGIC;
    c->crc = crc32((const uint32_t *)c, WORDS - 1);
}

bool cfg_ok(const cfg_t *c)
{
    return c->magic == MAGIC && c->crc == crc32((const uint32_t *)c, WORDS - 1);
}

static int newest(void)
{
    const cfg_t *a = hal_nv(0), *b = hal_nv(1);
    bool va = cfg_ok(a), vb = cfg_ok(b);
    if (va && vb)
        return (int32_t)(b->seq - a->seq) > 0;
    return va ? 0 : vb ? 1 : -1;
}

bool nv_load(cfg_t *c)
{
    int s = newest();
    if (s < 0)
        return false;
    *c = *(const cfg_t *)hal_nv(s);
    return true;
}

bool nv_save(cfg_t *c)
{
    static union { cfg_t c; uint32_t w[32]; } page;
    int s = newest();
    int dst = s < 0 ? 0 : 1 - s;
    c->seq = s < 0 ? 1 : ((const cfg_t *)hal_nv(s))->seq + 1;
    cfg_seal(c);
    for (int i = 0; i < 32; i++)
        page.w[i] = ~0u;
    page.c = *c;
    if (!hal_nv_write(dst, &page))
        return false;
    const cfg_t *r = hal_nv(dst);
    return cfg_ok(r) && r->crc == c->crc;
}
