#include "power_monitor.hpp"

namespace {
constexpr int TIMEOUT_MS = 5;
constexpr uint8_t CONFIG = 0x00, MANUFACTURER = 0xFE;
constexpr int16_t TEXAS = 0x5449;
// Все каналы, среднее из 4, шина 140 мкс, шунт 1,1 мс, непрерывно: полный круг 15 мс короче цикла управления.
constexpr uint16_t SETUP = 0x7227;
constexpr float SHUNT_LSB = 40e-6f / 8, BUS_LSB = 8e-3f / 8;  // значение сдвинуто влево на 3 бита
constexpr uint8_t shuntReg(int channel) { return uint8_t(1 + 2 * channel); }
constexpr uint8_t busReg(int channel) { return uint8_t(2 + 2 * channel); }
}  // namespace

bool PowerMonitor::begin(i2c_master_bus_handle_t bus, float shuntOhm, float inputShuntOhm) {
  ready_ = false;
  shunt_ = shuntOhm;
  inputShunt_ = inputShuntOhm;
  for (int i = 0; i < CHIPS; i++) {
    const uint16_t address = uint16_t(FIRST_ADDRESS + i);
    if (i2c_master_probe(bus, address, TIMEOUT_MS) != ESP_OK) return false;
    if (!device_[i]) {
      i2c_device_config_t device = {};
      device.dev_addr_length = I2C_ADDR_BIT_LEN_7;
      device.device_address = address;
      device.scl_speed_hz = 400000;
      if (i2c_master_bus_add_device(bus, &device, &device_[i]) != ESP_OK) return false;
    }
    int16_t id;
    if (!word(i, MANUFACTURER, id) || id != TEXAS) return false;
    const uint8_t setup[] = {CONFIG, uint8_t(SETUP >> 8), uint8_t(SETUP & 0xFF)};
    if (i2c_master_transmit(device_[i], setup, sizeof(setup), TIMEOUT_MS) != ESP_OK) return false;
  }
  return ready_ = true;
}

bool PowerMonitor::read(float amps[CHANNELS], float& volts, float& input) {
  if (!ready_) return false;
  int16_t raw;
  for (int i = 0; i < CHANNELS; i++) {
    if (!word(i / 3, shuntReg(i % 3), raw)) return false;
    amps[i] = raw * SHUNT_LSB / (i < 7 ? shunt_ : inputShunt_);
  }
  if (!word(0, busReg(0), raw)) return false;
  volts = raw * BUS_LSB;
  if (!word(2, busReg(1), raw)) return false;
  input = raw * BUS_LSB;
  return true;
}

bool PowerMonitor::word(int chip, uint8_t reg, int16_t& value) {
  uint8_t data[2];
  if (i2c_master_transmit_receive(device_[chip], &reg, 1, data, 2, TIMEOUT_MS) != ESP_OK) return false;
  value = int16_t(data[0] << 8 | data[1]);
  return true;
}
