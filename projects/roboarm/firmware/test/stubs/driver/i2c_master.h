// Подмена драйвера I²C из ESP-IDF: на шине PCA9685 и, если подключены, три INA3221, смоделированные по регистрам.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

using esp_err_t = int;
inline constexpr int ESP_OK = 0, ESP_FAIL = -1;
enum gpio_num_t : int {};
enum { I2C_NUM_0 = 0, I2C_CLK_SRC_DEFAULT = 0, I2C_ADDR_BIT_LEN_7 = 0 };
struct i2c_master_bus_config_t {
  int i2c_port; gpio_num_t sda_io_num, scl_io_num; int clk_source; uint8_t glitch_ignore_cnt;
  struct { uint32_t enable_internal_pullup : 1; } flags;
};
struct i2c_device_config_t { int dev_addr_length; uint16_t device_address; uint32_t scl_speed_hz; };
using i2c_master_bus_handle_t = void*;
using i2c_master_dev_handle_t = void*;

struct Chip {
  static constexpr float OSC_MHZ = 25;
  uint8_t reg[256] = {};
  bool connected = true;
  int writes = 0;
  std::vector<uint8_t> order;  // адреса регистров в порядке записи

  Chip() { powerOn(); }
  void powerOn() {
    for (uint8_t& r : reg) r = 0;
    reg[0x00] = 0x11;  // SLEEP | ALLCALL
    reg[0x01] = 0x04;
    for (int c = 0; c < 16; c++) reg[0x06 + 4 * c + 3] = 0x10;
    reg[0xFE] = 0x1E;
  }
  void put(uint8_t address, uint8_t value) {
    order.push_back(address);
    if (address == 0xFE && !(reg[0] & 0x10)) return;  // делитель пишется только во сне
    if (address >= 0xFA && address <= 0xFD)
      for (int c = 0; c < 16; c++) reg[0x06 + 4 * c + (address - 0xFA)] = value;
    else reg[address] = value;
  }
  float frequency() const { return OSC_MHZ * 1e6f / 4096 / (reg[0xFE] + 1); }
  bool active(int c) const { return !(reg[0] & 0x10) && !(reg[0x06 + 4 * c + 3] & 0x10); }
  float pulseUs(int c) const {
    const uint8_t* r = reg + 0x06 + 4 * c;
    return ((r[2] | (r[3] & 0x0F) << 8) - (r[0] | (r[1] & 0x0F) << 8)) * (reg[0xFE] + 1) / OSC_MHZ;
  }
};
inline Chip chip;


struct Monitor {
  uint16_t reg[256] = {};
  Monitor() { reg[0x00] = 0x7127; reg[0xFE] = 0x5449; }
  void set(int channel, float shuntV, float busV) {
    reg[1 + 2 * channel] = uint16_t(int16_t(lroundf(shuntV / 40e-6f) * 8));
    reg[2 + 2 * channel] = uint16_t(int16_t(lroundf(busV / 8e-3f) * 8));
  }
};
inline Monitor monitors[3];
inline bool monitorsConnected = false;

inline Monitor* monitorOf(void* handle) {
  for (Monitor& m : monitors) if (handle == &m) return &m;
  return nullptr;
}
inline esp_err_t i2c_new_master_bus(const i2c_master_bus_config_t*, i2c_master_bus_handle_t* bus) { *bus = &chip; return ESP_OK; }
inline esp_err_t i2c_master_bus_add_device(i2c_master_bus_handle_t, const i2c_device_config_t* c, i2c_master_dev_handle_t* d) {
  if (c->device_address == 0x40) *d = &chip;
  else *d = &monitors[c->device_address - 0x41];
  return ESP_OK;
}
inline esp_err_t i2c_master_bus_reset(i2c_master_bus_handle_t) { return ESP_OK; }
inline esp_err_t i2c_master_probe(i2c_master_bus_handle_t, uint16_t address, int) {
  if (address >= 0x41 && address <= 0x43) return monitorsConnected ? ESP_OK : ESP_FAIL;
  return chip.connected && address == 0x40 ? ESP_OK : ESP_FAIL;
}
inline esp_err_t i2c_master_transmit(i2c_master_dev_handle_t device, const uint8_t* data, size_t size, int) {
  if (Monitor* m = monitorOf(device)) {
    if (!monitorsConnected || size != 3) return ESP_FAIL;
    m->reg[data[0]] = uint16_t(data[1] << 8 | data[2]);
    return ESP_OK;
  }
  if (!chip.connected) return ESP_FAIL;
  chip.writes++;
  uint8_t address = data[0];
  for (size_t i = 1; i < size; i++) {
    chip.put(address, data[i]);
    if (chip.reg[0] & 0x20) address++;  // без AUTO_INCREMENT все байты попадут в один регистр
  }
  return ESP_OK;
}
inline esp_err_t i2c_master_transmit_receive(i2c_master_dev_handle_t device, const uint8_t* w, size_t, uint8_t* r, size_t size, int) {
  if (Monitor* m = monitorOf(device)) {
    if (!monitorsConnected || size != 2) return ESP_FAIL;
    r[0] = uint8_t(m->reg[w[0]] >> 8);
    r[1] = uint8_t(m->reg[w[0]] & 0xFF);
    return ESP_OK;
  }
  if (!chip.connected) return ESP_FAIL;
  for (size_t i = 0; i < size; i++) r[i] = chip.reg[w[0] + i];
  return ESP_OK;
}
