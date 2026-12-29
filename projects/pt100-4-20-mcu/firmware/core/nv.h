#pragma once
#include <stdbool.h>
#include <stdint.h>

#define CFG_IN_CAL 1u           /* resistance calibrated or accepted */
#define CFG_OUT_CAL 2u          /* current calibrated or accepted */

typedef struct {
    uint32_t magic, seq;
    float r_gain, r_ofs;        /* ohms = raw * r_gain + r_ofs */
    float i_k, i_o;             /* mA = duty * i_k + i_o */
    float t_lo, t_hi;           /* C at 4 and 20 mA */
    float alarm_ma;
    float in_tc, out_tc;        /* ppm/C of board temperature, from t_ref */
    float t_ref;
    uint32_t flags;
    uint32_t crc;               /* last */
} cfg_t;

void cfg_default(cfg_t *c);
void cfg_seal(cfg_t *c);        /* set magic and crc */
bool cfg_ok(const cfg_t *c);
bool nv_load(cfg_t *c);         /* newest valid of the two copies */
bool nv_save(cfg_t *c);         /* overwrites the older copy, verifies */
