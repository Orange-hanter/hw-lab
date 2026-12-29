/* PY32F002A port: registers only, no vendor HAL. Sources: PY32F002A datasheet rev 0.4 (pins,
 * AF), CMSIS header, vendor HAL v1 for the flash sequence (py32f0xx_hal_flash.c). */
#include "app.h"
#include "board.h"
#include "hal.h"

#define PWM_TOP 1024u               /* 10 bits at 7.8 kHz; the other 6 bits are dithered */
#define NV_ADDR 0x08004F00u         /* last two 128-byte pages of 20K, see the linker script */

static volatile uint32_t ms, pwm_ticks;
static volatile uint16_t pwm_duty;
static volatile char rx_line[48];
static volatile uint8_t rx_n;
static volatile bool rx_ready;

/* ------------------------------------------------------------ pins */
#define SET(pin) set_(pin)
#define CLR(pin) clr_(pin)
#define GET(pin) get_(pin)
static inline void set_(GPIO_TypeDef *g, int n) { g->BSRR = 1u << n; }
static inline void clr_(GPIO_TypeDef *g, int n) { g->BRR = 1u << n; }
static inline bool get_(GPIO_TypeDef *g, int n) { return g->IDR >> n & 1u; }

enum { IN = 0, OUT = 1, AF = 2 };
static void mode(GPIO_TypeDef *g, int n, uint32_t m, uint32_t af)
{
    g->AFR[n >> 3] = (g->AFR[n >> 3] & ~(15u << (n & 7) * 4)) | af << (n & 7) * 4;
    g->MODER = (g->MODER & ~(3u << n * 2)) | m << n * 2;
}

static void pull_up(GPIO_TypeDef *g, int n)
{
    g->PUPDR = (g->PUPDR & ~(3u << n * 2)) | 1u << n * 2;
}

/* ------------------------------------------------------------ interrupts */
void SysTick_Handler(void)
{
    ms++;
}

/* First-order sigma-delta: the 6 bits below the timer resolution become a carry. */
void TIM1_BRK_UP_TRG_COM_IRQHandler(void)
{
    static uint32_t acc;
    TIM1->SR = ~TIM_SR_UIF;
    acc = (acc & 63u) + pwm_duty;
    TIM1->CCR3 = acc >> 6;
    pwm_ticks++;
}

void USART1_IRQHandler(void)
{
    uint32_t sr = USART1->SR;
    char c = (char)USART1->DR;                  /* reading SR then DR clears RXNE and errors */
    if (!(sr & USART_SR_RXNE) || rx_ready)
        return;
    if (c == '\r' || c == '\n') {
        rx_line[rx_n < sizeof rx_line ? rx_n : 0] = 0;      /* an overlong line is dropped */
        rx_ready = rx_n > 0;
        rx_n = 0;
    } else if (rx_n < sizeof rx_line) {
        rx_line[rx_n++] = c;
    }
}

/* ------------------------------------------------------------ hal.h */
uint32_t hal_ms(void) { return ms; }
void hal_idle(void) { __WFI(); }
bool hal_drdy(void) { return !GET(PIN_DRDY); }
void hal_pwm(uint16_t duty) { pwm_duty = duty; }
const void *hal_nv(int slot) { return (const void *)(NV_ADDR + (uint32_t)slot * FLASH_PAGE_SIZE); }
void hal_reset(void) { NVIC_SystemReset(); }

/* Mode 1: data change on the rising SCLK edge, sampled on the falling one. Bit-banged: 40 bits
 * three times a conversion do not need the peripheral. */
void hal_spi(const uint8_t *tx, uint8_t *rx, int n)
{
    CLR(PIN_CS);
    __NOP();
    for (int i = 0; i < n; i++) {
        uint8_t out = tx[i], in = 0;
        for (int b = 0; b < 8; b++, out = (uint8_t)(out << 1)) {
            SET(PIN_SCLK);
            if (out & 0x80)
                SET(PIN_DIN);
            else
                CLR(PIN_DIN);
            __NOP();
            CLR(PIN_SCLK);
            in = (uint8_t)(in << 1 | GET(PIN_DOUT));
        }
        rx[i] = in;
    }
    __NOP();
    SET(PIN_CS);
}

void hal_tx(const char *s)
{
    for (; *s; s++) {
        while (!(USART1->SR & USART_SR_TXE))
            ;                                   /* the longest answer takes 0.15 s; watchdog 1 s */
        USART1->DR = (uint8_t)*s;
    }
}

#define RAMFUNC __attribute__((section(".ramfunc"), noinline, long_call))

/* Runs from RAM with interrupts off: the flash cannot be read while it is written. */
static RAMFUNC void flash_page(uint32_t addr, const uint32_t *src)
{
    FLASH->CR |= FLASH_CR_PER;
    *(volatile uint32_t *)addr = 0xFF;
    while (FLASH->SR & FLASH_SR_BSY)
        ;
    FLASH->SR = FLASH_SR_EOP | FLASH_SR_WRPERR | FLASH_SR_OPTVERR;
    FLASH->CR &= ~FLASH_CR_PER;
    FLASH->CR |= FLASH_CR_PG;
    for (int i = 0; i < 32; i++) {
        if (i == 31)
            FLASH->CR |= FLASH_CR_PGSTRT;
        ((volatile uint32_t *)addr)[i] = src[i];
    }
    while (FLASH->SR & FLASH_SR_BSY)
        ;
    FLASH->SR = FLASH_SR_EOP | FLASH_SR_WRPERR | FLASH_SR_OPTVERR;
    FLASH->CR &= ~FLASH_CR_PG;
}

bool hal_nv_write(int slot, const void *page)
{
    const uint32_t *t = (const uint32_t *)0x1FFF0F30u;      /* factory timings for 8 MHz HSI */
    uint32_t addr = NV_ADDR + (uint32_t)slot * FLASH_PAGE_SIZE;
    IWDG->KR = 0xAAAA;
    __disable_irq();
    FLASH->TS0 = t[0] & 0xFF;
    FLASH->TS1 = t[0] >> 16 & 0x1FF;
    FLASH->TS3 = t[0] >> 8 & 0xFF;
    FLASH->TS2P = t[1] & 0xFF;
    FLASH->TPS3 = t[1] >> 16 & 0x7FF;
    FLASH->PERTPE = t[2] & 0x1FFFF;
    FLASH->SMERTPE = t[3] & 0x1FFFF;
    FLASH->PRGTPE = t[4] & 0xFFFF;
    FLASH->PRETPE = t[4] >> 16 & 0x3FFF;
    FLASH->KEYR = FLASH_KEY1;
    FLASH->KEYR = FLASH_KEY2;
    while (FLASH->SR & FLASH_SR_BSY)
        ;
    flash_page(addr, page);
    FLASH->CR |= FLASH_CR_LOCK;
    __enable_irq();
    const uint32_t *a = (const uint32_t *)addr, *b = page;
    for (int i = 0; i < 32; i++)
        if (a[i] != b[i])
            return false;
    return true;
}

/* ------------------------------------------------------------ start */
static void init(void)
{
    /* watchdog first: LSI / 32, 1 s. Fed only while the main loop and the PWM interrupt run. */
    IWDG->KR = 0xCCCC;
    IWDG->KR = 0x5555;
    IWDG->PR = 3;
    IWDG->RLR = 1024;
    IWDG->KR = 0xAAAA;

    /* 8 MHz HSI with the factory trim */
    RCC->ICSCR = (RCC->ICSCR & 0xFFFF0000u) | 1u << 13 | (*(const uint32_t *)0x1FFF0F04u & 0x1FFFu);
    RCC->IOPENR = RCC_IOPENR_GPIOAEN | RCC_IOPENR_GPIOBEN | RCC_IOPENR_GPIOFEN;
    RCC->APBENR2 |= RCC_APBENR2_TIM1EN | RCC_APBENR2_USART1EN;

    SET(PIN_CS);
    mode(PIN_CS, OUT, 0);
    mode(PIN_SCLK, OUT, 0);
    mode(PIN_DIN, OUT, 0);
    mode(PIN_DOUT, IN, 0);
    mode(PIN_DRDY, IN, 0);
    pull_up(PIN_DRDY);
    pull_up(PIN_UART_RX);
    mode(PIN_UART_RX, AF, 8);
    mode(PIN_UART_TX, AF, 8);

    TIM1->ARR = PWM_TOP - 1;
    TIM1->CCMR2 = 6u << TIM_CCMR2_OC3M_Pos | TIM_CCMR2_OC3PE;       /* PWM mode 1, preload */
    TIM1->CCER = TIM_CCER_CC3E;
    TIM1->BDTR = TIM_BDTR_MOE;
    TIM1->EGR = TIM_EGR_UG;
    TIM1->DIER = TIM_DIER_UIE;
    TIM1->CR1 = TIM_CR1_ARPE | TIM_CR1_CEN;
    mode(PIN_PWM, AF, 13);

    USART1->BRR = (HCLK + BAUD / 2) / BAUD;
    USART1->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;

    SysTick_Config(HCLK / 1000);
    NVIC_SetPriority(TIM1_BRK_UP_TRG_COM_IRQn, 0);
    NVIC_SetPriority(USART1_IRQn, 1);
    NVIC_EnableIRQ(TIM1_BRK_UP_TRG_COM_IRQn);
    NVIC_EnableIRQ(USART1_IRQn);
}

int main(void)
{
    init();
    app_init();
    uint32_t last = pwm_ticks;
    for (;;) {
        app_poll();
        if (rx_ready) {
            char line[sizeof rx_line];
            for (unsigned i = 0; i < sizeof line; i++)
                line[i] = rx_line[i];
            line[sizeof line - 1] = 0;
            rx_ready = false;
            app_line(line);
        }
        if (pwm_ticks != last) {
            last = pwm_ticks;
            IWDG->KR = 0xAAAA;
        }
        __WFI();
    }
}
