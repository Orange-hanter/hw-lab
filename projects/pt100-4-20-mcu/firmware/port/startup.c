#include <stddef.h>
#include <stdint.h>

extern uint32_t _estack, _sdata, _edata, _sidata, _sbss, _ebss;
int main(void);

/* the compiler may emit calls to these; the toolchain may come without a libc */
__attribute__((used)) void *memcpy(void *d, const void *s, size_t n)
{
    unsigned char *a = d;
    const unsigned char *b = s;
    while (n--)
        *a++ = *b++;
    return d;
}

__attribute__((used)) void *memset(void *d, int c, size_t n)
{
    unsigned char *a = d;
    while (n--)
        *a++ = (unsigned char)c;
    return d;
}

void Reset_Handler(void)
{
    for (uint32_t *s = &_sidata, *d = &_sdata; d < &_edata;)
        *d++ = *s++;
    for (uint32_t *d = &_sbss; d < &_ebss;)
        *d++ = 0;
    main();
    for (;;)
        ;
}

/* Faults and stray interrupts hang here until the watchdog resets the chip. */
void Default_Handler(void)
{
    for (;;)
        ;
}

void SysTick_Handler(void);
void TIM1_BRK_UP_TRG_COM_IRQHandler(void);
void USART1_IRQHandler(void);

#define D Default_Handler
__attribute__((section(".isr_vector"), used)) static void (*const vectors[48])(void) = {
    (void (*)(void))&_estack, Reset_Handler, D, D, 0, 0, 0, 0, 0, 0, 0, D, 0, 0, D, SysTick_Handler,
    /* 0 */ D, D, D, D, D, D, D, D, D, D, D, D, D,
    /* 13 */ TIM1_BRK_UP_TRG_COM_IRQHandler, D, D, D, D, D, D, D, D, D, D, D, D, D,
    /* 27 */ USART1_IRQHandler, D, D, D, D,
};
