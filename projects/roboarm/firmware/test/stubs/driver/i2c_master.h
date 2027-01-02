// Подмена драйвера I²C из ESP-IDF: на первой шине PCA9685 и, если подключены, три INA3221, на второй два TMAG5273; чипы смоделированы по регистрам.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

using esp_err_t = int;
inline constexpr int ESP_OK = 0, ESP_FAIL = -1;
enum gpio_num_t : int {};
enum { I2C_NUM_0 = 0, I2C_NUM_1 = 1, I2C_CLK_SRC_DEFAULT = 0, I2C_ADDR_BIT_LEN_7 = 0 };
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

struct Hall {  // TMAG5273
  uint8_t reg[32] = {};
  int16_t xyz[3] = {};
  int reads = 0;
  explicit Hall(uint8_t version) : version_(version) { powerOn(); }
  void powerOn() {
    for (uint8_t& r : reg) r = 0;
    reg[0x0D] = version_;
    reg[0x0E] = 0x49;
    reg[0x0F] = 0x54;
    reg[0x18] = 0x10;
  }
  void put(uint8_t address, uint8_t value) {
    if (address == 0x18) reg[0x18] &= uint8_t(~(value & 0x10));
    else if (address < 0x0D) reg[address] = value;
  }

 private:
  uint8_t version_;
};
inline Hall halls[2] = {Hall(1), Hall(2)};
inline constexpr uint8_t HALL_ADDRESS[2] = {0x35, 0x22};
inline bool hallsConnected = false;
inline int hallNoise = 0;       // столько следующих кадров испорчены помехой
inline Hall* lastHall = nullptr;

inline int hallOf(void* handle) {
  for (int i = 0; i < 2; i++) if (handle == &halls[i]) return i;
  return -1;
}
// Таблица из datasheet, раздел 6.5.1.3.6: каждый бит отдельно, чтобы не повторять цикл драйвера.
inline uint8_t hallCrc(uint8_t c, uint8_t v) {
  auto d = [&](int i) { return v >> i & 1; };
  auto p = [&](int i) { return c >> i & 1; };
  const int n[8] = {d(7) ^ d(6) ^ d(0) ^ p(0) ^ p(6) ^ p(7), d(6) ^ d(1) ^ d(0) ^ p(0) ^ p(1) ^ p(6),
                    d(6) ^ d(2) ^ d(1) ^ d(0) ^ p(0) ^ p(1) ^ p(2) ^ p(6), d(7) ^ d(3) ^ d(2) ^ d(1) ^ p(1) ^ p(2) ^ p(3) ^ p(7),
                    d(4) ^ d(3) ^ d(2) ^ p(2) ^ p(3) ^ p(4), d(5) ^ d(4) ^ d(3) ^ p(3) ^ p(4) ^ p(5),
                    d(6) ^ d(5) ^ d(4) ^ p(4) ^ p(5) ^ p(6), d(7) ^ d(6) ^ d(5) ^ p(5) ^ p(6) ^ p(7)};
  uint8_t out = 0;
  for (int i = 0; i < 8; i++) out |= uint8_t(n[i] << i);
  return out;
}

inline Monitor* monitorOf(void* handle) {
  for (Monitor& m : monitors) if (handle == &m) return &m;
  return nullptr;
}
inline esp_err_t i2c_new_master_bus(const i2c_master_bus_config_t*, i2c_master_bus_handle_t* bus) { *bus = &chip; return ESP_OK; }
inline esp_err_t i2c_master_bus_add_device(i2c_master_bus_handle_t, const i2c_device_config_t* c, i2c_master_dev_handle_t* d) {
  if (c->device_address == 0x40) *d = &chip;
  else if (c->device_address == HALL_ADDRESS[0]) *d = &halls[0];
  else if (c->device_address == HALL_ADDRESS[1]) *d = &halls[1];
  else *d = &monitors[c->device_address - 0x41];
  return ESP_OK;
}
inline esp_err_t i2c_master_bus_reset(i2c_master_bus_handle_t) { return ESP_OK; }
inline esp_err_t i2c_master_probe(i2c_master_bus_handle_t, uint16_t address, int) {
  if (address >= 0x41 && address <= 0x43) return monitorsConnected ? ESP_OK : ESP_FAIL;
  return chip.connected && address == 0x40 ? ESP_OK : ESP_FAIL;
}
inline esp_err_t i2c_master_receive(i2c_master_dev_handle_t device, uint8_t* r, size_t size, int) {
  const int i = hallOf(device);
  if (i < 0 || !hallsConnected) return ESP_FAIL;
  Hall& h = halls[i];
  h.reads++;
  uint8_t frame[8] = {};
  const bool fast = (h.reg[0] & 3) == 1 && (h.reg[1] & 3) == 2 && h.reg[2] == 0x70;
  for (int a = 0; a < 3 && fast; a++) {
    frame[2 * a] = uint8_t(h.xyz[a] >> 8);
    frame[2 * a + 1] = uint8_t(h.xyz[a] & 0xFF);
  }
  frame[6] = h.reg[0x18] | 1;
  uint8_t crc = hallCrc(0xFF, uint8_t(HALL_ADDRESS[i] << 1 | 1));
  for (int k = 0; k < 7; k++) crc = hallCrc(crc, frame[k]);
  frame[7] = lastHall == &h ? crc : uint8_t(crc ^ 0x5A);  // после другого чипа первая CRC неверна
  lastHall = &h;
  if (hallNoise > 0) hallNoise--, frame[2] ^= 0x10;
  for (size_t k = 0; k < size && k < 8; k++) r[k] = frame[k];
  return ESP_OK;
}
inline esp_err_t i2c_master_transmit(i2c_master_dev_handle_t device, const uint8_t* data, size_t size, int) {
  if (const int i = hallOf(device); i >= 0) {
    if (!hallsConnected) return ESP_FAIL;
    for (size_t k = 1; k < size; k++) halls[i].put(uint8_t(data[0] + k - 1), data[k]);
    return ESP_OK;
  }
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
  if (const int i = hallOf(device); i >= 0) {
    if (!hallsConnected) return ESP_FAIL;
    const bool standard = (halls[i].reg[0] & 3) == 0;  // в быстром чтении адрес регистра не действует
    for (size_t k = 0; k < size; k++) r[k] = standard ? halls[i].reg[(w[0] + k) & 31] : 0xEE;
    return ESP_OK;
  }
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
