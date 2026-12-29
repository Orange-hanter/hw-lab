/* Host test: the application against a model of ADS1220 (command level), the sensor wiring with
 * its leads, IDAC mismatch, the XTR115 output stage and the two flash pages. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "app.h"
#include "hal.h"

/* ------------------------------------------------------------ the circuit */
static struct {
    double r, lead[4];              /* sensor, leads 1..3 */
    double i1, i2, rref, adc_gain;  /* IDACs, reference resistor, ADC gain error */
    double out_k, out_o;            /* real output stage: mA = duty * k + o */
    double tb;
    bool dead, corrupt, nv_fail;
    uint8_t reg[4];
    bool ready, armed;
    uint32_t t_ready;
    int32_t code;
    uint16_t duty, duty_at_write;
    uint32_t now;
    uint32_t nv[2][32];
    int nv_writes;
    bool was_reset;
} m;
static char tx[2048];

#define OPEN 1e9


/* Nodal solution: terminals 1..3, IDACs into 1 and 2 (compliance 4.1 V), Rref from 3 to ground */
static void nodes(double ia, double ib, double v[4])
{
    double e = 1 / m.rref, g1 = 1 / m.lead[1], g2 = 1 / (m.lead[2] + m.r), g3 = 1 / m.lead[3];
    /* star point s: leads 1, 3 and the sensor + lead 2 */
    for (int pass = 0; pass < 3; pass++) {
        double i3 = ia + ib;
        v[3] = i3 / e;
        double s = v[3] + i3 / g3;
        v[2] = s + ia / g2;
        v[1] = s + ib / g1;
        if (v[2] > 4.1) {
            ia = s < 4.1 ? (4.1 - s) * g2 : 0;
            v[2] = 4.1;
        }
        if (v[1] > 4.1) {
            ib = s < 4.1 ? (4.1 - s) * g1 : 0;
            v[1] = 4.1;
        }
        if (s > 4.1) {              /* no return path: everything sits at the compliance limit */
            ia = ib = 0.5 * 4.1 / (1 / g3 + 1 / e);
        }
    }
}

static int32_t sat(double x)
{
    x = floor(x * 8388608.0 + 0.5);
    return x > 8388607 ? 8388607 : x < -8388608 ? -8388608 : (int32_t)x;
}

static void convert(void)
{
    double v[4], cur[] = {0, 10e-6, 50e-6, 100e-6, 250e-6, 500e-6, 1e-3, 1.5e-3};
    double k = cur[m.reg[2] & 7] / 250e-6, ia = 0, ib = 0;
    int mux1 = m.reg[3] >> 5, mux2 = m.reg[3] >> 2 & 7;
    ia += (mux1 == 3) * m.i1 * k + (mux2 == 3) * m.i2 * k;     /* AIN2 = terminal 2 */
    ib += (mux1 == 4) * m.i1 * k + (mux2 == 4) * m.i2 * k;     /* AIN3 = terminal 1 */
    nodes(ia, ib, v);
    if (m.reg[1] & 2)
        m.code = (int32_t)lrint(m.tb / 0.03125) * 1024;
    else if (m.reg[0] >> 4 == 12)
        m.code = sat(v[3] / 4 / 2.048);
    else {
        double gain = 1 << (m.reg[0] >> 1 & 7), ref = m.reg[2] >> 6 == 1 ? v[3] : 2.048;
        m.code = sat((v[2] - v[1]) * gain * m.adc_gain / (ref > 1e-3 ? ref : 1e-3));
    }
}

uint32_t hal_ms(void) { return m.now; }
void hal_idle(void) { m.now++; }
bool hal_drdy(void)
{
    if (m.armed && !m.dead && m.now >= m.t_ready) {
        m.armed = false;
        m.ready = true;
        convert();
    }
    return m.ready && !m.dead;
}
void hal_spi(const uint8_t *t, uint8_t *r, int n)
{
    memset(r, m.dead ? 0xFF : 0, (size_t)n);
    if (m.dead)
        return;
    m.ready = false;
    if (t[0] == 0x06) {
        memset(m.reg, 0, 4);
        m.armed = false;
    } else if (t[0] == 0x08) {
        m.armed = true;
        m.t_ready = m.now + 55;
    } else if (t[0] == 0x10 && n == 4) {
        r[1] = (uint8_t)(m.code >> 16);
        r[2] = (uint8_t)(m.code >> 8);
        r[3] = (uint8_t)m.code;
    } else if (t[0] == 0x23 && n == 5) {
        memcpy(r + 1, m.reg, 4);
        if (m.corrupt)
            r[3] ^= 0x04;
    } else if (t[0] == 0x43 && n == 5) {
        memcpy(m.reg, t + 1, 4);
    } else {
        printf("FAIL unknown SPI command %02x\n", t[0]);
        exit(1);
    }
}
void hal_pwm(uint16_t d) { m.duty = d; }
const void *hal_nv(int s) { return m.nv[s]; }
bool hal_nv_write(int s, const void *p)
{
    m.duty_at_write = m.duty;
    m.nv_writes++;
    if (m.nv_fail) {
        memset(m.nv[s], 0xFF, 128);
        return false;
    }
    memcpy(m.nv[s], p, 128);
    return true;
}
void hal_tx(const char *s) { strncat(tx, s, sizeof tx - strlen(tx) - 1); }
void hal_reset(void) { m.was_reset = true; }

/* ------------------------------------------------------------ helpers */
static int fails;
static void check(const char *what, double got, double want, double tol)
{
    if (!(fabs(got - want) <= tol)) {
        printf("FAIL %s: got %.5f, want %.5f +- %.5f\n", what, got, want, tol);
        fails++;
    }
}

static double iec(double t)         /* independent of core/pt100.c: double, straight from the norm */
{
    double r = 1 + 3.9083e-3 * t - 5.775e-7 * t * t;
    return 100 * (t < 0 ? r - 4.183e-12 * (t - 100) * t * t * t : r);
}
static double loop_ma(void) { return m.duty / 65536.0 * m.out_k + m.out_o; }
static void run_ms(uint32_t ms)
{
    for (uint32_t end = m.now + ms; m.now < end; m.now++)
        app_poll();
}
static bool say(const char *s)
{
    char b[48];
    strcpy(b, s);
    tx[0] = 0;
    app_line(b);
    size_t n = strlen(tx);
    return n >= 4 && !strcmp(tx + n - 4, "OK\r\n");
}
static void need(const char *s)
{
    if (!say(s)) {
        printf("FAIL command \"%s\" refused: %s", s, tx);
        fails++;
    }
}
static void refuse(const char *s)
{
    if (say(s)) {
        printf("FAIL command \"%s\" accepted\n", s);
        fails++;
    }
}
static void board(void)
{
    memset(&m, 0, sizeof m);
    memset(m.nv, 0xFF, sizeof m.nv);
    m.r = 100;
    m.lead[1] = m.lead[2] = m.lead[3] = 0.1;
    m.i1 = m.i2 = 250e-6;
    m.rref = 3300;
    m.adc_gain = 1;
    m.out_k = 25.1004;
    m.tb = 25;
}
static void ready_board(void)       /* nominal parts, accepted without calibration */
{
    board();
    app_init();
    need("accept");
    need("save");
    run_ms(3000);
}

/* ------------------------------------------------------------ tests */
int main(void)
{
    char s[64];

    /* transfer function, IDAC mismatch of 1 %, 5 ohm leads */
    ready_board();
    m.i1 *= 1.01;
    m.lead[1] = m.lead[2] = m.lead[3] = 5;
    for (int t = -50; t <= 150; t += 10) {
        m.r = iec(t);
        run_ms(8000);
        snprintf(s, sizeof s, "T at %d C", t);
        check(s, app.t, t, 0.01);
        snprintf(s, sizeof s, "loop current at %d C", t);
        check(s, loop_ma(), 4 + 16 * (t + 50) / 200.0, 0.001);
    }
    check("fault", app.fault, 0, 0);

    /* saturation */
    m.r = iec(300);
    run_ms(8000);
    check("above range", loop_ma(), 20.5, 0.002);
    m.r = iec(-100);
    run_ms(8000);
    check("below range", loop_ma(), 3.8, 0.002);
    check("T at -100 C", app.t, -100, 0.02);

    /* blank flash and no calibration: alarm */
    board();
    app_init();
    check("current before the first conversion", loop_ma(), 3.5, 0.002);
    run_ms(3000);
    check("blank: current", loop_ma(), 3.5, 0.002);
    check("blank: fault", app.fault, F_CFG | F_UNCAL, 0);
    need("accept");
    check("not saved: fault", app.fault, F_CFG, 0);
    need("save");
    check("saved: fault", app.fault, 0, 0);
    if (m.duty_at_write / 65536.0 * m.out_k < 11.9) {
        printf("FAIL flash written at %.2f mA\n", m.duty_at_write / 65536.0 * m.out_k);
        fails++;
    }

    /* every broken wire, short, dead or corrupted ADC: alarm within 1 s, then recovery */
    for (int c = 1; c <= 6; c++) {
        ready_board();
        m.r = iec(20);
        run_ms(3000);
        if (c <= 3)
            m.lead[c] = OPEN;
        else if (c == 4)
            m.r = 0;
        else if (c == 5)
            m.dead = true;
        else
            m.corrupt = true;
        run_ms(1000);
        snprintf(s, sizeof s, "failure %d: current", c);
        check(s, loop_ma(), 3.5, 0.002);
        snprintf(s, sizeof s, "failure %d: fault", c);
        check(s, app.fault, c <= 3 ? F_OPEN : c == 4 ? F_SHORT : F_ADC, 0);
        m.lead[1] = m.lead[2] = m.lead[3] = 0.1;
        m.r = iec(20);
        m.dead = m.corrupt = false;
        run_ms(4000);
        snprintf(s, sizeof s, "failure %d: recovery", c);
        check(s, loop_ma(), 4 + 16 * 70 / 200.0, 0.002);
    }

    /* one bad reading does not move the output */
    ready_board();
    m.r = iec(20);
    run_ms(3000);
    double before = loop_ma();
    m.lead[2] = OPEN;
    run_ms(60);
    m.lead[2] = 0.1;
    for (int i = 0; i < 1000; i++) {
        run_ms(1);
        check("glitch", loop_ma(), before, 0.002);
    }

    /* calibration of a board with real tolerances */
    board();
    m.rref = 3300 * 1.001;
    m.adc_gain = 0.999;
    m.out_k = 25.1004 * 1.008;
    m.out_o = 0.012;
    app_init();
    run_ms(1000);
    refuse("rhi 157.325");
    refuse("trim20 20.1");
    m.r = 80.306;
    run_ms(5000);
    need("rlo 80.306");
    refuse("rhi 100");
    m.r = 157.325;
    run_ms(5000);
    need("rhi 157.325");
    refuse("trim4 4.0");
    need("out 4");
    snprintf(s, sizeof s, "trim4 %.4f", loop_ma());
    need(s);
    need("out 20");
    snprintf(s, sizeof s, "trim20 %.4f", loop_ma());
    need(s);
    need("auto");
    need("save");
    run_ms(500);
    app_init();                         /* power cycle */
    for (int t = -50; t <= 150; t += 50) {
        m.r = iec(t);
        run_ms(8000);
        snprintf(s, sizeof s, "calibrated: current at %d C", t);
        check(s, loop_ma(), 4 + 16 * (t + 50) / 200.0, 0.002);
    }

    /* temperature compensation: +10 ppm/C reference, output stage +20 ppm/C */
    need("tref 25");
    need("tcin -10");                   /* a larger Rref reads low */
    need("tcout 20");
    m.tb = 75;
    m.rref *= 1 + 10e-6 * 50;
    m.out_k *= 1 + 20e-6 * 50;
    m.r = iec(150);
    run_ms(12000);
    check("compensated at 75 C", loop_ma(), 20, 0.003);

    /* two copies: a failed write or a damaged page leaves the other one */
    ready_board();
    need("range 0 100");
    need("save");
    need("range 0 300");
    m.nv_fail = true;
    refuse("save");
    m.nv_fail = false;
    app_init();
    m.r = iec(50);
    run_ms(6000);
    check("after a failed write", loop_ma(), 12, 0.002);
    m.nv[0][5] ^= 1;
    m.nv[1][5] ^= 1;
    app_init();
    run_ms(6000);
    check("both copies damaged", loop_ma(), 3.5, 0.002);

    /* forced output ends by itself; bad input is refused */
    ready_board();
    m.r = iec(50);
    run_ms(5000);
    need("out 7.25");
    check("forced", loop_ma(), 7.25, 0.001);
    m.now += 601000;
    run_ms(5000);
    check("forced output expired", loop_ma(), 12, 0.002);
    static const char *bad[] = {"out", "out x", "out 30", "out 4x", "range 100 50", "range 1",
                                "alarm 12", "statx", "tcin 1000", "-", "save1", "out 4..5"};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++)
        refuse(bad[i]);
    need("stat");
    if (!strstr(tx, "R=119.") || !strstr(tx, " T=50.0") || !strstr(tx, " F=0\r\n")) {
        printf("FAIL stat: %s", tx);
        fails++;
    }

    printf(fails ? "%d failure(s)\n" : "ok\n", fails);
    return fails != 0;
}
