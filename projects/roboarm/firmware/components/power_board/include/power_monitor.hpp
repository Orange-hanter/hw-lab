#pragma once
#include <cstdint>

#include "driver/i2c_master.h"

// Три INA3221 платы roboarm-ctrl: по каналу на серво и схват, восьмой канал стоит на входе 12 В, девятый свободен.
class PowerMonitor {
 public:
  static constexpr int CHANNELS = 8;

  // false — платы нет: рука собрана из готовых модулей.
  bool begin(i2c_master_bus_handle_t bus, float shuntOhm, float inputShuntOhm);
  // amps[0..6] — серво и схват, amps[7] — вход; volts — шина серво, input — вход 12 В.
  bool read(float amps[CHANNELS], float& volts, float& input);

 private:
  static constexpr int CHIPS = 3;
  static constexpr uint8_t FIRST_ADDRESS = 0x41;  // 0x40 занят PCA9685
  bool word(int chip, uint8_t reg, int16_t& value);

  i2c_master_dev_handle_t device_[CHIPS] = {};
  bool ready_ = false;
  float shunt_ = 1, inputShunt_ = 1;
};
