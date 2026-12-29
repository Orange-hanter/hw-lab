/* Measurement cycle, fault handling, current output, UART commands. No register access here:
 * everything goes through hal.h, so test/test_app.c runs this file against a circuit model. */
#include "app.h"
#include "ads1220.h"
#include "hal.h"
#include "pt100.h"

#define R_REF 3300.0f
#define R_FS (2.0f * R_REF / ADC_GAIN)      /* 412.5 ohms: IDAC cancels, SBAS501D eq. 23 */
#define R_SHORT 15.0f                       /* Pt100 at -200 C is 18.5 ohms */
#define VREF_MIN 1.35f                      /* nominal 1.65 V, IDAC +-6 %; a broken wire halves it */
#define VREF_MAX 1.95f
#define MA_LO 3.8f                          /* saturation limits, NAMUR NE43 */
#define MA_HI 20.5f
#define CONV_MS 150u                        /* one conversion takes about 55 ms */
#define DEBOUNCE 3
#define FORCE_MS 600000u
#define TEMP_EVERY 32

app_state_t app;
static cfg_t cfg;
static adc_ch_t ch;
static uint32_t t_start, t_force;
static float r_raw, r_a, r_b, forced, trim_ma, trim_duty, cal_raw, cal_ohm;
static uint32_t sensor_fault, seen_fault;
static int same, cycle;
static bool have_r, trim_ok, cal_ok;

/* ------------------------------------------------------------ output */
static float duty_for(float ma)
{
    float d = (ma - cfg.i_o) / cfg.i_k;
    return d * (1.0f - cfg.out_tc * 1e-6f * (app.tb - cfg.t_ref));
}

static void put_ma(float ma)
{
    float d = duty_for(ma) * 65536.0f + 0.5f;
    app.ma = ma;
    hal_pwm(d < 0.0f ? 0 : d > 65535.0f ? 65535 : (uint16_t)d);
}

static void output(void)
{
    if (!cfg_ok(&cfg) && !nv_load(&cfg)) {  /* RAM upset: take the stored copy, else alarm */
        cfg_default(&cfg);
        app.fault |= F_CFG;
    }
    uint32_t f = sensor_fault | (app.fault & F_CFG);
    if ((cfg.flags & (CFG_IN_CAL | CFG_OUT_CAL)) != (CFG_IN_CAL | CFG_OUT_CAL))
        f |= F_UNCAL;
    app.fault = f;
    if (forced > 0.0f && hal_ms() - t_force > FORCE_MS)
        forced = 0.0f;
    if (forced > 0.0f) {
        put_ma(forced);
    } else if (f || !have_r) {
        put_ma(cfg.alarm_ma);
    } else {
        float ma = 4.0f + 16.0f * (app.t - cfg.t_lo) / (cfg.t_hi - cfg.t_lo);
        put_ma(ma < MA_LO ? MA_LO : ma > MA_HI ? MA_HI : ma);
    }
}

/* ------------------------------------------------------------ measurement */
static void set_fault(uint32_t f)
{
    same = f == seen_fault ? same + 1 : 1;
    seen_fault = f;
    if (same >= DEBOUNCE) {
        same = DEBOUNCE;
        if (f && !sensor_fault)
            have_r = false;                 /* restart the filter after a fault */
        sensor_fault = f;
    }
}

static void convert(void)
{
    float r = r_raw * cfg.r_gain + cfg.r_ofs;
    app.r = r * (1.0f - cfg.in_tc * 1e-6f * (app.tb - cfg.t_ref));
    app.t = pt100_temp(app.r);
}

static void cycle_done(void)
{
    float r = 0.5f * (r_a + r_b);
    uint32_t f = 0;
    if (app.vref < VREF_MIN || app.vref > VREF_MAX || r_a > 0.999f * R_FS || r_b > 0.999f * R_FS ||
        r_a < -R_SHORT || r_b < -R_SHORT)
        f = F_OPEN;
    else if (r < R_SHORT)
        f = F_SHORT;
    set_fault(f);
    if (f)
        return;                             /* the last good value stands until the debounce ends */
    float d = r - r_raw;
    if (!have_r || d > 1.0f || d < -1.0f)
        r_raw = r;
    else
        r_raw += 0.25f * d;
    have_r = true;
    convert();
}

static void start(adc_ch_t c)
{
    ch = c;
    t_start = hal_ms();
    ads_start(c);
}

static void wait_ms(uint32_t ms)
{
    uint32_t t = hal_ms();
    while (hal_ms() - t < ms)
        hal_idle();
}

static void restart(adc_ch_t c)
{
    ads_reset();
    wait_ms(2);
    start(c);
}

static void conversion(int32_t code)
{
    float r = (float)code / ADC_FS * R_FS;
    switch (ch) {
    case ADC_RTD_A:
        r_a = r;
        start(ADC_RTD_B);
        return;
    case ADC_RTD_B:
        r_b = r;
        start(ADC_VREF);
        return;
    case ADC_VREF:
        app.vref = (float)code / ADC_FS * 2.048f * 4.0f;
        cycle_done();
        if (++cycle >= TEMP_EVERY) {
            cycle = 0;
            start(ADC_TEMP);
            return;
        }
        break;
    case ADC_TEMP:
        app.tb = (float)(code >> 10) * 0.03125f;
        break;
    }
    start(ADC_RTD_A);
}

void app_init(void)
{
    app = (app_state_t){.tb = 25.0f};
    sensor_fault = seen_fault = 0;
    same = cycle = 0;
    have_r = trim_ok = cal_ok = false;
    forced = 0.0f;
    if (!nv_load(&cfg)) {
        cfg_default(&cfg);
        app.fault = F_CFG;
    }
    output();
    restart(ADC_TEMP);
}

void app_poll(void)
{
    if (hal_drdy()) {
        int32_t code;
        if (ads_read(ch, &code)) {
            conversion(code);
        } else {
            set_fault(F_ADC);
            restart(ADC_RTD_A);
        }
        output();
    } else if (hal_ms() - t_start > CONV_MS) {
        set_fault(F_ADC);
        restart(ADC_RTD_A);
        output();
    }
}

/* ------------------------------------------------------------ commands */
static void put_num(float v, int dec)
{
    char b[16];
    int i = sizeof b;
    if (v > 2e6f || v < -2e6f) {
        hal_tx("ovf");
        return;
    }
    int32_t n = (int32_t)(v * (dec ? 1000.0f : 1.0f) + (v < 0 ? -0.5f : 0.5f));
    uint32_t u = n < 0 ? (uint32_t)-n : (uint32_t)n;
    b[--i] = 0;
    for (int d = 0; d <= dec || u; d++) {
        if (dec && d == dec)
            b[--i] = '.';
        b[--i] = (char)('0' + u % 10);
        u /= 10;
    }
    if (n < 0)
        b[--i] = '-';
    hal_tx(b + i);
}

static void field(const char *name, float v)
{
    hal_tx(name);
    put_num(v, 3);
}

/* Next argument as a decimal number; false = missing or malformed. */
static bool arg(char **s, float *v)
{
    char *p = *s;
    while (*p == ' ')
        p++;
    bool neg = *p == '-', any = false, frac = false;
    if (neg)
        p++;
    float x = 0.0f, k = 1.0f;
    for (;; p++) {
        if (*p == '.' && !frac) {
            frac = true;
        } else if (*p >= '0' && *p <= '9') {
            any = true;
            x = x * 10.0f + (float)(*p - '0');
            if (frac)
                k *= 10.0f;
        } else {
            break;
        }
    }
    if (!any || (*p && *p != ' '))
        return false;
    *v = (neg ? -x : x) / k;
    *s = p;
    return true;
}

static bool cmd(char **s, const char *name)
{
    char *p = *s;
    while (*name)
        if (*p++ != *name++)
            return false;
    if (*p && *p != ' ')
        return false;
    *s = p;
    return true;
}

static bool in(float v, float lo, float hi)
{
    return v >= lo && v <= hi;
}

static bool save(void)
{
    float keep = forced;
    forced = 12.0f;                 /* flash programming draws up to 2.9 mA: give the loop room */
    t_force = hal_ms();
    put_ma(forced);
    wait_ms(200);
    bool ok = nv_save(&cfg);
    forced = keep;
    if (ok)
        app.fault &= ~F_CFG;
    output();
    return ok;
}

static void print_stat(void)
{
    field("R=", app.r);
    field(" T=", app.t);
    field(" I=", app.ma);
    field(" TB=", app.tb);
    field(" VREF=", app.vref);
    field(" RAW=", r_raw);
    hal_tx(" F=");
    put_num((float)app.fault, 0);
    hal_tx("\r\n");
}

static void print_cfg(void)
{
    field("RG=", cfg.r_gain);
    field(" RO=", cfg.r_ofs);
    field(" IK=", cfg.i_k);
    field(" IO=", cfg.i_o);
    field(" LO=", cfg.t_lo);
    field(" HI=", cfg.t_hi);
    field(" AL=", cfg.alarm_ma);
    field(" TCI=", cfg.in_tc);
    field(" TCO=", cfg.out_tc);
    field(" TR=", cfg.t_ref);
    hal_tx(" CAL=");
    put_num((float)cfg.flags, 0);
    hal_tx("\r\n");
}

static bool run(char *s)
{
    float a, b;
    /* commands that leave the configuration alone */
    if (cmd(&s, "stat")) {
        print_stat();
        return true;
    }
    if (cmd(&s, "cfg")) {
        print_cfg();
        return true;
    }
    if (cmd(&s, "auto")) {
        forced = 0.0f;
        output();
        return true;
    }
    if (cmd(&s, "out")) {
        if (!arg(&s, &a) || !in(a, 3.5f, 22.0f))
            return false;
        forced = a;
        t_force = hal_ms();
        output();
        return true;
    }
    if (cmd(&s, "trim4")) {                     /* measured current while "out 4" is on */
        if (!arg(&s, &a) || forced != 4.0f || !in(a, 3.5f, 4.5f))
            return false;
        trim_ma = a;
        trim_duty = duty_for(4.0f);
        return trim_ok = true;
    }
    if (cmd(&s, "rlo")) {                       /* precision resistor instead of the sensor */
        if (!arg(&s, &a) || seen_fault || !have_r || !in(a, 20.0f, 390.0f))
            return false;
        cal_ohm = a;
        cal_raw = r_raw;
        return cal_ok = true;
    }
    if (cmd(&s, "save"))
        return save();
    if (cmd(&s, "reset")) {
        hal_reset();
        return true;
    }

    /* commands that change it (in RAM, until "save") */
    if (cmd(&s, "trim20")) {                    /* same at "out 20": computes both constants */
        if (!arg(&s, &a) || !trim_ok || forced != 20.0f || !in(a, 18.0f, 22.0f))
            return false;
        float k = (a - trim_ma) / (duty_for(20.0f) - trim_duty), o = trim_ma - k * trim_duty;
        if (!in(k, 24.0f, 26.2f) || !in(o, -0.2f, 0.2f))
            return false;
        cfg.i_k = k;
        cfg.i_o = o;
        cfg.flags |= CFG_OUT_CAL;
        trim_ok = false;
    } else if (cmd(&s, "rhi")) {
        if (!arg(&s, &a) || !cal_ok || seen_fault || !have_r || !in(a, cal_ohm + 30.0f, 390.0f) ||
            r_raw < cal_raw + 25.0f)
            return false;
        float g = (a - cal_ohm) / (r_raw - cal_raw), o = cal_ohm - g * cal_raw;
        if (!in(g, 0.98f, 1.02f) || !in(o, -1.0f, 1.0f))
            return false;
        cfg.r_gain = g;
        cfg.r_ofs = o;
        cfg.flags |= CFG_IN_CAL;
        cal_ok = false;
    } else if (cmd(&s, "range")) {
        if (!arg(&s, &a) || !arg(&s, &b) || !in(a, -200.0f, 600.0f) || !in(b, a + 20.0f, 600.0f))
            return false;
        cfg.t_lo = a;
        cfg.t_hi = b;
    } else if (cmd(&s, "alarm")) {
        if (!arg(&s, &a) || !(in(a, 3.4f, 3.6f) || in(a, 21.0f, 22.0f)))
            return false;
        cfg.alarm_ma = a;
    } else if (cmd(&s, "tcin")) {
        if (!arg(&s, &a) || !in(a, -200.0f, 200.0f))
            return false;
        cfg.in_tc = a;
    } else if (cmd(&s, "tcout")) {
        if (!arg(&s, &a) || !in(a, -200.0f, 200.0f))
            return false;
        cfg.out_tc = a;
    } else if (cmd(&s, "tref")) {               /* board temperature during calibration */
        if (!arg(&s, &a) || !in(a, -40.0f, 85.0f))
            return false;
        cfg.t_ref = a;
    } else if (cmd(&s, "accept")) {             /* run on nominal values without calibration */
        cfg.flags |= CFG_IN_CAL | CFG_OUT_CAL;
    } else if (cmd(&s, "default")) {
        cfg_default(&cfg);
    } else {
        return false;
    }
    cfg_seal(&cfg);
    if (have_r)
        convert();
    output();
    return true;
}

void app_line(char *s)
{
    if (*s)
        hal_tx(run(s) ? "OK\r\n" : "ERR\r\n");
}
