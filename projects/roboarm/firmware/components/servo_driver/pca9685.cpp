#include "pca9685.hpp"

#include <cmath>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {
constexpr int TIMEOUT_MS = 10;
constexpr uint8_t MODE1 = 0x00, MODE2 = 0x01, LED0_ON_L = 0x06, ALL_OFF_H = 0xFD, PRESCALE = 0xFE;
constexpr uint8_t SLEEP = 0x10, AUTO_INCREMENT = 0x20, TOTEM_POLE = 0x04, FULL_OFF = 0x10;
constexpr uint8_t channelReg(uint8_t channel) { return LED0_ON_L + 4 * channel; }
}  // namespace

bool Pca9685::begin(int sda, int scl, uint8_t address, uint32_t oscillatorHz) {
  address_ = address;
  prescale_ = uint8_t(lroundf(oscillatorHz / (4096.0f * 50)) - 1);
  ticksPerUs_ = oscillatorHz / 1e6f / (prescale_ + 1);

  i2c_master_bus_config_t bus = {};
  bus.i2c_port = I2C_NUM_0;
  bus.sda_io_num = gpio_num_t(sda);
  bus.scl_io_num = gpio_num_t(scl);
  bus.clk_source = I2C_CLK_SRC_DEFAULT;
  bus.glitch_ignore_cnt = 7;
  bus.flags.enable_internal_pullup = true;
  if (i2c_new_master_bus(&bus, &bus_) != ESP_OK) return false;

  i2c_device_config_t device = {};
  device.dev_addr_length = I2C_ADDR_BIT_LEN_7;
  device.device_address = address;
  device.scl_speed_hz = 400000;
  return i2c_master_bus_add_device(bus_, &device, &device_) == ESP_OK;
}

bool Pca9685::present() {
  if (!device_) return false;
  if (i2c_master_probe(bus_, address_, TIMEOUT_MS) == ESP_OK) return true;
  // Перезагрузка посреди передачи может оставить SDA прижатой: сброс шины отпускает её.
  i2c_master_bus_reset(bus_);
  return i2c_master_probe(bus_, address_, TIMEOUT_MS) == ESP_OK;
}

bool Pca9685::outputsActive(bool& active) {
  uint8_t mode, high;
  active = false;
  if (!read(MODE1, mode)) return false;
  if (mode & SLEEP) return true;
  for (uint8_t channel = 0; channel < 16; channel++) {
    if (!read(channelReg(channel) + 3, high)) return false;
    if (!(high & FULL_OFF)) active = true;
  }
  return true;
}

bool Pca9685::reset() {
  // Делитель частоты меняется только во сне, а каналы гасим раньше, чтобы не выдать обрезанный импульс.
  if (!set(ALL_OFF_H, FULL_OFF) || !set(MODE1, SLEEP | AUTO_INCREMENT) || !set(PRESCALE, prescale_) ||
      !set(MODE2, TOTEM_POLE) || !set(MODE1, AUTO_INCREMENT))
    return false;
  vTaskDelay(pdMS_TO_TICKS(2));  // генератору нужно 500 мкс после сна
  return true;
}

bool Pca9685::writePulse(uint8_t channel, float us) {
  const uint16_t off = uint16_t(lroundf(us * ticksPerUs_));
  const uint8_t data[] = {channelReg(channel), 0, 0, uint8_t(off & 0xFF), uint8_t(off >> 8 & 0x0F)};
  return write(data, sizeof(data));
}

bool Pca9685::off(uint8_t channel) { return set(channelReg(channel) + 3, FULL_OFF); }

bool Pca9685::write(const uint8_t* data, size_t size) {
  return device_ && i2c_master_transmit(device_, data, size, TIMEOUT_MS) == ESP_OK;
}

bool Pca9685::read(uint8_t reg, uint8_t& value) {
  return device_ && i2c_master_transmit_receive(device_, &reg, 1, &value, 1, TIMEOUT_MS) == ESP_OK;
}

bool Pca9685::set(uint8_t reg, uint8_t value) {
  const uint8_t data[] = {reg, value};
  return write(data, sizeof(data));
}
