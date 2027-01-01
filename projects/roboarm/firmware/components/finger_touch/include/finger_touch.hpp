#pragma once
#include <cstdint>

#include "driver/i2c_master.h"

// Два TMAG5273 в пальцах (плата roboarm-touch) на отдельной шине I²C: обрыв кабеля в руке не должен мешать PCA9685.
class FingerTouch {
 public:
  static constexpr int CHIPS = 2;

  // false — пальцев нет; read() сам повторяет поиск раз в секунду.
  bool begin(int sda, int scl);
  // Поле в мТл: [левый, правый][x, y, z]. false — хотя бы один палец не ответил или ответ не прошёл проверку.
  bool read(float field[CHIPS][3]);
  bool ready() const { return ready_; }

 private:
  static constexpr uint8_t ADDRESS[CHIPS] = {0x35, 0x22};  // TMAG5273A и TMAG5273B
  bool setup();
  bool setupChip(int i);
  bool put(int i, uint8_t reg, uint8_t value);
  bool get(int i, uint8_t reg, uint8_t& value);
  bool frame(int i, float field[3]);

  i2c_master_bus_handle_t bus_ = nullptr;
  i2c_master_dev_handle_t device_[CHIPS] = {};
  float lsb_[CHIPS] = {};  // мТл
  bool ready_ = false;
  int errors_ = 0, wait_ = 0;
};
