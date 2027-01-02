/* Port of the drill press core to the Raspberry Pi Pico on the board drill-press-ctl. Pins: projects/drill-press-ctl/check_netlist.py
 *
 * 1 kHz timer interrupt: ADC, buttons, encoder, press_step(), PWM.
 * Main loop: display, settings in flash, telemetry on UART0 (115200), watchdog.
 */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "hardware/clocks.h"
#include "hardware/flash.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/irq.h"
#include "hardware/pwm.h"
#include "hardware/spi.h"
#include "hardware/sync.h"
#include "hardware/timer.h"
#include "hardware/watchdog.h"
#include "pico/stdlib.h"
#include "press.h"

enum {
    PIN_RPWM = 2, PIN_LPWM = 3, PIN_SDA = 4, PIN_SCL = 5, PIN_EN = 6, PIN_K1 = 7, PIN_HALL = 8, PIN_ENC_A = 9, PIN_ENC_B = 10, PIN_ENC_SW = 11, PIN_START = 12, PIN_STOP = 13,
    PIN_PEDAL = 14, PIN_GUARD = 15, PIN_MISO = 16, PIN_CS = 17, PIN_SCK = 18, PIN_MOSI = 19, PIN_ESTOP_OK = 20, PIN_FAN = 21, PIN_LIGHT = 22, PIN_BUZZER = 26, PIN_LED_START = 27
};

#define OLED_ADDR 0x3c
#ifndef OLED_OFFSET
#define OLED_OFFSET 2                     /* SH1106: 132 columns, the panel starts at 2. SSD1306: build with -DOLED_OFFSET=0 */
#endif
#define FLASH_AT (PICO_FLASH_SIZE_BYTES - FLASH_SECTOR_SIZE)
#define MAGIC 0x44503033u

static press_t press;
static volatile uint32_t ticks, hall_edges, hall_period, hall_last;
static uint16_t raw[N_CH];
static float zero_ratio;
static volatile float i_now, bus_now;
static uint32_t pwm_top;

/* ------------------------------------------------------------------ inputs */
static void __not_in_flash_func(on_hall)(uint gpio, uint32_t events)
{
    (void)gpio; (void)events;
    uint32_t now = time_us_32(), dt = now - hall_last;
    if (dt < 1500) return;                       /* 2 x RPM_MAX gives 2.3 ms between the magnets */
    hall_period = dt;
    hall_last = now;
    hall_edges++;
}

static uint16_t adc_read_ch(unsigned ch)           /* MCP3208, single ended */
{
    uint8_t tx[3] = {(uint8_t)(0x06 | ch >> 2), (uint8_t)(ch << 6), 0}, rx[3];
    gpio_put(PIN_CS, 0);
    spi_write_read_blocking(spi0, tx, rx, 3);
    gpio_put(PIN_CS, 1);
    return (uint16_t)((rx[1] & 0x0f) << 8 | rx[2]);
}

static int encoder(void)                           /* one step per detent: four transitions */
{
    static const int8_t turn[16] = {0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0};
    static uint8_t last = 3;
    static int sum;
    uint8_t now = (uint8_t)(gpio_get(PIN_ENC_A) << 1 | gpio_get(PIN_ENC_B));
    sum += turn[last << 2 | now];
    last = now;
    int step = 0;
    if (now == 3) { step = sum >= 3 ? 1 : sum <= -3 ? -1 : 0; sum = 0; }
    return step;
}

/* ------------------------------------------------------------------ outputs */
static void bridge(float duty)
{
    uint16_t level = (uint16_t)(fminf(fabsf(duty), 1.0f) * (float)(pwm_top + 1));
    pwm_set_gpio_level(PIN_RPWM, duty > 0.0f ? level : 0);
    pwm_set_gpio_level(PIN_LPWM, duty < 0.0f ? level : 0);
}

static bool tick(struct repeating_timer *t)
{
    (void)t;
    static unsigned slow = CH_DEPTH;
    raw[CH_CURRENT] = adc_read_ch(CH_CURRENT);
    raw[slow] = adc_read_ch(slow);                 /* the others one after another: each every 7 ms */
    slow = slow == CH_5V ? CH_DEPTH : slow + 1;

    /* zero of the current sensor: mean of the first 256 ms, before anything can turn */
    static int settle = 20, left = 256;
    if (settle) { settle--; ticks++; return true; }
    if (left) { zero_ratio += adc_ratio(raw[CH_CURRENT], raw[CH_5V]) / 256.0f; left--; ticks++; return true; }

    press_in_t in = {
        .i_motor = adc_current(raw[CH_CURRENT], raw[CH_5V], zero_ratio), .v_bus = adc_bus(raw[CH_BUS]), .v_5 = adc_5v(raw[CH_5V]), .depth_raw = adc_depth(raw[CH_DEPTH]),
        .t_motor = adc_ntc(raw[CH_T_MOTOR]), .t_bridge = adc_ntc(raw[CH_T_BRIDGE]),
        .start = !gpio_get(PIN_START), .stop = gpio_get(PIN_STOP), .pedal = !gpio_get(PIN_PEDAL), .guard_closed = !gpio_get(PIN_GUARD), .estop_ok = gpio_get(PIN_ESTOP_OK),
        .enc_press = !gpio_get(PIN_ENC_SW), .enc_steps = encoder()};
    uint32_t irq = save_and_disable_interrupts();
    in.hall_edges = hall_edges;
    in.hall_period_us = hall_period;
    restore_interrupts(irq);
    if (fabsf(zero_ratio - 0.643f) > 0.04f) in.v_5 = 0.0f;   /* 2.5 V x 18/28 against 5 V / 2; sensor missing or not at zero: reported as a broken sensor */

    i_now = in.i_motor;
    bus_now = in.v_bus;
    press_out_t out;
    press_step(&press, &in, &out);
    bridge(out.duty);
    gpio_put(PIN_EN, out.bridge_en);
    gpio_put(PIN_K1, out.relay);
    gpio_put(PIN_FAN, out.fan);
    gpio_put(PIN_LIGHT, out.light);
    gpio_put(PIN_BUZZER, out.buzzer);
    gpio_put(PIN_LED_START, out.led_start);
    ticks++;
    return true;
}

/* ------------------------------------------------------------------ display */
static void oled_cmd(const uint8_t *c, size_t n)
{
    uint8_t b[32] = {0};
    memcpy(b + 1, c, n);
    (void)i2c_write_timeout_us(i2c0, OLED_ADDR, b, n + 1, false, 5000);
}

static void oled_init(void)
{
    static const uint8_t setup[] = {0xae, 0xd5, 0x80, 0xa8, 0x3f, 0xd3, 0x00, 0x40, 0x8d, 0x14, 0xa1, 0xc8, 0xda, 0x12, 0x81, 0x9f, 0xd9, 0xf1, 0xdb, 0x40, 0xa4, 0xa6, 0xaf};
    oled_cmd(setup, sizeof setup);
}

static void oled_show(uint8_t fb[8][128])
{
    for (int page = 0; page < 8; page++) {
        const uint8_t at[] = {(uint8_t)(0xb0 | page), OLED_OFFSET & 0x0f, 0x10 | OLED_OFFSET >> 4};
        oled_cmd(at, sizeof at);
        uint8_t b[129] = {0x40};
        memcpy(b + 1, fb[page], 128);
        (void)i2c_write_timeout_us(i2c0, OLED_ADDR, b, sizeof b, false, 10000);
    }
}

/* ------------------------------------------------------------------ settings */
typedef struct { uint32_t magic; settings_t set; uint32_t sum; } saved_t;

static uint32_t sum_of(const settings_t *s)
{
    uint32_t h = 2166136261u;
    const uint8_t *b = (const uint8_t *)s;
    for (size_t k = 0; k < sizeof *s; k++) h = (h ^ b[k]) * 16777619u;
    return h;
}

static const settings_t *load(void)
{
    const saved_t *f = (const saved_t *)(XIP_BASE + FLASH_AT);
    return f->magic == MAGIC && f->sum == sum_of(&f->set) ? &f->set : NULL;
}

static void save(void)                             /* only with the motor off: interrupts stand still for about 50 ms */
{
    static uint8_t page[FLASH_PAGE_SIZE];
    uint32_t irq = save_and_disable_interrupts();
    if (press.state == ST_IDLE) {
        saved_t s;
        memset(&s, 0, sizeof s);
        s.magic = MAGIC;
        memcpy(&s.set, &press.set, sizeof s.set);
        s.sum = sum_of(&s.set);
        memset(page, 0xff, sizeof page);
        memcpy(page, &s, sizeof s);
        flash_range_erase(FLASH_AT, FLASH_SECTOR_SIZE);
        flash_range_program(FLASH_AT, page, sizeof page);
        press.dirty = false;
    }
    restore_interrupts(irq);
}

/* ------------------------------------------------------------------ */
static void output(uint pin) { gpio_init(pin); gpio_put(pin, 0); gpio_set_dir(pin, GPIO_OUT); }
static void input_up(uint pin) { gpio_init(pin); gpio_set_dir(pin, GPIO_IN); gpio_pull_up(pin); }

int main(void)
{
    static const uint8_t outs[] = {PIN_EN, PIN_K1, PIN_FAN, PIN_LIGHT, PIN_BUZZER, PIN_LED_START}, ins[] = {PIN_HALL, PIN_ENC_A, PIN_ENC_B, PIN_ENC_SW, PIN_START, PIN_STOP, PIN_PEDAL, PIN_GUARD};
    for (size_t k = 0; k < sizeof outs; k++) output(outs[k]);
    for (size_t k = 0; k < sizeof ins; k++) input_up(ins[k]);
    gpio_init(PIN_ESTOP_OK);                       /* divider on the board, no pull */

    pwm_top = clock_get_hz(clk_sys) / PWM_HZ - 1;
    gpio_set_function(PIN_RPWM, GPIO_FUNC_PWM);
    gpio_set_function(PIN_LPWM, GPIO_FUNC_PWM);
    uint slice = pwm_gpio_to_slice_num(PIN_RPWM);  /* GP2 and GP3 are A and B of the same slice */
    pwm_set_wrap(slice, (uint16_t)pwm_top);
    pwm_set_both_levels(slice, 0, 0);
    pwm_set_enabled(slice, true);

    stdio_init_all();
    spi_init(spi0, 1000000);
    gpio_set_function(PIN_SCK, GPIO_FUNC_SPI);
    gpio_set_function(PIN_MOSI, GPIO_FUNC_SPI);
    gpio_set_function(PIN_MISO, GPIO_FUNC_SPI);
    gpio_init(PIN_CS); gpio_put(PIN_CS, 1); gpio_set_dir(PIN_CS, GPIO_OUT);
    i2c_init(i2c0, 400000);
    gpio_set_function(PIN_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_SCL, GPIO_FUNC_I2C);
    sleep_ms(50);
    oled_init();

    bool bitten = watchdog_caused_reboot();
    printf("drill-press%s\n", bitten ? ", restarted by the watchdog" : "");
    press_init(&press, load());
    for (unsigned ch = 0; ch < N_CH; ch++) raw[ch] = adc_read_ch(ch);
    gpio_set_irq_enabled_with_callback(PIN_HALL, GPIO_IRQ_EDGE_FALL, true, &on_hall);
    irq_set_priority(IO_IRQ_BANK0, PICO_HIGHEST_IRQ_PRIORITY);      /* before the control step, which would delay the time stamp */
    static struct repeating_timer timer;
    add_repeating_timer_us(-1000000 / CTRL_HZ, tick, NULL, &timer);
    watchdog_enable(300, true);

    uint32_t seen = 0, drawn = 0, told = 0, changed = 0;
    static uint8_t fb[8][128];
    for (;;) {
        if (ticks != seen) { seen = ticks; watchdog_update(); }        /* fed only while the control interrupt is alive */
        uint32_t now = to_ms_since_boot(get_absolute_time());
        if (now - drawn >= 100) {
            drawn = now;
            press_t copy;
            uint32_t irq = save_and_disable_interrupts();
            copy = press;
            restore_interrupts(irq);
            ui_draw(&copy, fb);
            oled_show(fb);
            if (!copy.dirty) changed = now;
            else if (copy.state == ST_IDLE && now - changed > 3000) { save(); changed = now; }
            if (now - told >= 200) {                                   /* state, fault, bus V, motor V, A wanted, A measured, motor rad/s, spindle rpm, gear, trim, N*m, mm */
                told = now;
                printf("%d,%d,%.2f,%.2f,%.2f,%.2f,%.0f,%.0f,%d,%.3f,%.2f,%.2f\n", (int)copy.state, (int)copy.fault, (double)bus_now, (double)copy.v, (double)copy.i_ref, (double)i_now, (double)copy.w_motor, (double)copy.rpm,
                       copy.gear + 1, (double)copy.trim, (double)copy.torque, (double)copy.depth);
            }
        }
    }
}
