#include "ads1220.h"
#include "hal.h"

#define CMD_RESET 0x06
#define CMD_START 0x08
#define CMD_RDATA 0x10
#define CMD_RREG 0x20
#define CMD_WREG 0x40

static const uint8_t regs[4][4] = {
    /* MUX|GAIN, DR 20 SPS|normal|single|TS, VREF ext|50+60 Hz|IDAC 250 uA, I1MUX|I2MUX */
    [ADC_RTD_A] = {0x08, 0x00, 0x54, 0x70},     /* AIN0-AIN1, x16; IDAC1 AIN2, IDAC2 AIN3 */
    [ADC_RTD_B] = {0x08, 0x00, 0x54, 0x8C},     /* IDAC1 AIN3, IDAC2 AIN2 */
    [ADC_VREF] = {0xC0, 0x00, 0x54, 0x70},
    [ADC_TEMP] = {0x08, 0x02, 0x54, 0x70},
};

void ads_reset(void)
{
    uint8_t tx = CMD_RESET, rx;
    hal_spi(&tx, &rx, 1);
}

void ads_start(adc_ch_t ch)
{
    uint8_t tx[5] = {CMD_WREG | 3}, rx[5];
    for (int i = 0; i < 4; i++)
        tx[i + 1] = regs[ch][i];
    hal_spi(tx, rx, 5);
    tx[0] = CMD_START;
    hal_spi(tx, rx, 1);
}

bool ads_read(adc_ch_t ch, int32_t *code)
{
    uint8_t tx[5] = {CMD_RDATA}, rx[5];
    hal_spi(tx, rx, 4);
    *code = (int32_t)((uint32_t)rx[1] << 24 | (uint32_t)rx[2] << 16 | (uint32_t)rx[3] << 8) >> 8;
    tx[0] = CMD_RREG | 3;
    hal_spi(tx, rx, 5);
    for (int i = 0; i < 4; i++)
        if (rx[i + 1] != regs[ch][i])
            return false;
    return true;
}
