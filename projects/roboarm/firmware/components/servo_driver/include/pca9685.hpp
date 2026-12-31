#pragma once
#include <cstddef>
#include <cstdint>

#include "driver/i2c_master.h"

// Шестнадцать каналов сервоимпульсов 50 Гц по I²C.
class Pca9685 {
 public:
  bool begin(int sda, int scl, uint8_t address, uint32_t oscillatorHz);

  bool present();
  // Выдаёт ли чип импульсы прямо сейчас. Только чтение регистров.
  bool outputsActive(bool& active);
  // Выключает все каналы и ставит 50 Гц.
  bool reset();
  bool writePulse(uint8_t channel, float us);
  bool off(uint8_t channel);
  i2c_master_bus_handle_t bus() const { return bus_; }

 private:
  bool write(const uint8_t* data, size_t size);
  bool read(uint8_t reg, uint8_t& value);
  bool set(uint8_t reg, uint8_t value);

  i2c_master_bus_handle_t bus_ = nullptr;
  i2c_master_dev_handle_t device_ = nullptr;
  uint8_t address_ = 0;
  uint8_t prescale_ = 0;
  float ticksPerUs_ = 0;
};
