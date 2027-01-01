#include "finger_touch.hpp"

namespace {
constexpr int TIMEOUT_MS = 5;
constexpr int MAX_ERRORS = 5;    // циклов подряд до перенастройки
constexpr int RETRY_CALLS = 50;  // раз в секунду при цикле 50 Гц
constexpr uint8_t DEVICE_CONFIG_1 = 0x00, DEVICE_CONFIG_2 = 0x01, SENSOR_CONFIG_1 = 0x02, SENSOR_CONFIG_2 = 0x03, INT_CONFIG_1 = 0x08,
                  DEVICE_ID = 0x0D, MANUFACTURER_LSB = 0x0E, MANUFACTURER_MSB = 0x0F, CONV_STATUS = 0x18;
constexpr uint8_t STANDARD_READ = 0x00;
// CRC, поправка на магнит NdFeB 0,12 %/K, среднее из 32, чтение одной командой: X, Y, Z, состояние, CRC.
constexpr uint8_t FAST_READ = 1 << 7 | 1 << 5 | 5 << 2 | 1;
constexpr uint8_t LOW_NOISE_CONTINUOUS = 1 << 4 | 2, XYZ = 7 << 4, WIDE_RANGE = 3, MASK_INT = 1;
constexpr uint8_t POWER_ON_RESET = 1 << 4, DIAG_FAIL = 1 << 1;

uint8_t crc8(uint8_t crc, uint8_t data) {  // x⁸ + x² + x + 1
  crc ^= data;
  for (int i = 0; i < 8; i++) crc = uint8_t(crc & 0x80 ? crc << 1 ^ 0x07 : crc << 1);
  return crc;
}
}  // namespace

bool FingerTouch::begin(int sda, int scl) {
  i2c_master_bus_config_t bus = {};
  bus.i2c_port = I2C_NUM_1;
  bus.sda_io_num = gpio_num_t(sda);
  bus.scl_io_num = gpio_num_t(scl);
  bus.clk_source = I2C_CLK_SRC_DEFAULT;
  bus.glitch_ignore_cnt = 7;
  bus.flags.enable_internal_pullup = true;
  if (i2c_new_master_bus(&bus, &bus_) != ESP_OK) {
    bus_ = nullptr;
    return false;
  }
  for (int i = 0; i < CHIPS; i++) {
    i2c_device_config_t device = {};
    device.dev_addr_length = I2C_ADDR_BIT_LEN_7;
    device.device_address = ADDRESS[i];
    device.scl_speed_hz = 100000;  // около метра кабеля рядом с проводами серво
    if (i2c_master_bus_add_device(bus_, &device, &device_[i]) != ESP_OK) return false;
  }
  return setup();
}

bool FingerTouch::setup() {
  errors_ = 0;
  wait_ = RETRY_CALLS;
  ready_ = device_[0] && device_[1] && setupChip(0) && setupChip(1);
  return ready_;
}

bool FingerTouch::setupChip(int i) {
  uint8_t version, lsb, msb;
  // После перезагрузки ESP32 чип остаётся в быстром чтении: сначала вернуть обычное, иначе регистры не прочесть.
  if (!put(i, DEVICE_CONFIG_1, STANDARD_READ) || !get(i, MANUFACTURER_LSB, lsb) || !get(i, MANUFACTURER_MSB, msb) || !get(i, DEVICE_ID, version))
    return false;
  if (lsb != 0x49 || msb != 0x54) return false;
  version &= 3;
  if (version != 1 && version != 2) return false;
  lsb_[i] = version == 1 ? 1 / 410.0f : 1 / 125.0f;  // ±80 мТл у x1, ±266 мТл у x2
  return put(i, SENSOR_CONFIG_1, XYZ) && put(i, SENSOR_CONFIG_2, WIDE_RANGE) && put(i, INT_CONFIG_1, MASK_INT) &&
         put(i, CONV_STATUS, POWER_ON_RESET) && put(i, DEVICE_CONFIG_2, LOW_NOISE_CONTINUOUS) && put(i, DEVICE_CONFIG_1, FAST_READ);
}

bool FingerTouch::read(float field[CHIPS][3]) {
  if (!device_[0] || !device_[1]) return false;
  if (!ready_) {
    if (--wait_ <= 0) {
      i2c_master_bus_reset(bus_);  // оборванная передача могла оставить SDA прижатой
      setup();
    }
    return false;  // первый отсчёт после настройки — в следующем цикле
  }
  if (frame(0, field[0]) && frame(1, field[1])) {
    errors_ = 0;
    return true;
  }
  if (++errors_ >= MAX_ERRORS) {
    ready_ = false;
    wait_ = RETRY_CALLS;
  }
  return false;
}

// Datasheet, 6.5.1.3.6: после обмена с другим чипом первая CRC может быть неверной, поэтому кадр читается дважды.
bool FingerTouch::frame(int i, float field[3]) {
  uint8_t d[8];
  for (int k = 0; k < 2; k++)
    if (i2c_master_receive(device_[i], d, sizeof(d), TIMEOUT_MS) != ESP_OK) return false;
  uint8_t crc = crc8(0xFF, uint8_t(ADDRESS[i] << 1 | 1));
  for (int k = 0; k < 7; k++) crc = crc8(crc, d[k]);
  if (crc != d[7]) return false;
  if (d[6] & (POWER_ON_RESET | DIAG_FAIL)) {  // питание в кабеле моргнуло: настройки пропали
    ready_ = false;
    wait_ = 1;
    return false;
  }
  for (int a = 0; a < 3; a++) field[a] = int16_t(d[2 * a] << 8 | d[2 * a + 1]) * lsb_[i];
  return true;
}

bool FingerTouch::put(int i, uint8_t reg, uint8_t value) {
  const uint8_t data[] = {reg, value};
  return i2c_master_transmit(device_[i], data, sizeof(data), TIMEOUT_MS) == ESP_OK;
}

bool FingerTouch::get(int i, uint8_t reg, uint8_t& value) {
  return i2c_master_transmit_receive(device_[i], &reg, 1, &value, 1, TIMEOUT_MS) == ESP_OK;
}
