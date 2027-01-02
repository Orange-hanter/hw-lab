// Две задачи: приём строк из UART и цикл управления 50 Гц. Всем состоянием руки владеет
// цикл управления, строки приходят к нему через очередь.
#include <cstdio>
#include <cstring>

#include "arm.hpp"
#include "driver/gpio.h"
#include "driver/uart.h"
#include "driver/uart_vfs.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "finger_touch.hpp"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "pca9685.hpp"
#include "power_monitor.hpp"
#include "robot_model.hpp"
#include "sdkconfig.h"
#include "settings.hpp"

namespace {
constexpr uart_port_t UART = UART_NUM_0;
constexpr gpio_num_t RAIL = gpio_num_t(CONFIG_ROBOARM_RAIL_GPIO), STOP = gpio_num_t(CONFIG_ROBOARM_STOP_GPIO);
constexpr TickType_t PERIOD = pdMS_TO_TICKS(20);
struct Line { char text[100]; };
QueueHandle_t lines;

class EspHardware : public Hardware {
 public:
  Pca9685 pca;
  PowerMonitor monitor;
  FingerTouch fingers;
  bool board = false;

  // Плата найдена по трём INA3221. Без них выводы не трогаем: в сборке из модулей они могут быть заняты.
  void beginBoard() {
    board = monitor.begin(pca.bus(), CONFIG_ROBOARM_SHUNT_MOHM / 1000.0f, CONFIG_ROBOARM_INPUT_SHUNT_MOHM / 1000.0f);
    if (!board) return;
    // Перезагрузка не должна уронить руку: если серво ещё работают, ключ остаётся включённым до RESUME.
    gpio_set_level(RAIL, driverStatus() == DriverStatus::OUTPUTS_ACTIVE);
    gpio_set_direction(RAIL, GPIO_MODE_OUTPUT);
    gpio_set_direction(STOP, GPIO_MODE_INPUT);
  }
  void setRail(bool on) override { if (board) gpio_set_level(RAIL, on); }
  bool readPower(Power& p) override {
    if (!board) return false;
    float amps[PowerMonitor::CHANNELS], input;
    if (!monitor.read(amps, p.volts, input)) return false;
    memcpy(p.amps, amps, sizeof(p.amps));
    p.stopPressed = !gpio_get_level(STOP);  // контакт разомкнут или провод оборван
    return true;
  }

  bool readTouch(FingerField (&f)[FINGERS]) override {
    float field[FingerTouch::CHIPS][3];
    if (!fingers.read(field)) return false;
    for (int i = 0; i < FINGERS; i++) f[i] = {field[i][0], field[i][1], field[i][2]};
    return true;
  }
  bool loadTouch(TouchCalib& c) override { return settings::load(c); }
  bool saveTouch(const TouchCalib& c) override { return settings::save(c); }

  DriverStatus driverStatus() override {
    bool active;
    if (!pca.present() || !pca.outputsActive(active)) return DriverStatus::ABSENT;
    return active ? DriverStatus::OUTPUTS_ACTIVE : DriverStatus::OUTPUTS_OFF;
  }
  bool resetDriver() override { return pca.reset(); }
  bool writePulses(const float us[CHANNELS], const bool on[CHANNELS]) override {
    bool ok = true;
    for (int i = 0; i < CHANNELS; i++) {
      const uint8_t channel = i < 6 ? robot::JOINTS[i].channel : robot::GRIPPER_CHANNEL;
      ok = (on[i] ? pca.writePulse(channel, us[i]) : pca.off(channel)) && ok;
    }
    return ok;
  }
  bool loadCalibration(Calibration& c) override { return settings::load(c); }
  bool saveCalibration(const Calibration& c) override { return settings::save(c); }
  bool loadPose(SavedPose& p) override { return settings::load(p); }
  bool savePose(const SavedPose& p) override { return settings::save(p); }
  void print(const char* line) override {
    uart_write_bytes(UART, line, strlen(line));
    uart_write_bytes(UART, "\r\n", 2);
  }
};

const char* resetReason() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "power-on or EN";
    case ESP_RST_PANIC: return "panic";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT: return "watchdog";
    case ESP_RST_BROWNOUT: return "brownout: check the 5 V supply";
    default: return "other";
  }
}

void controlTask(void*) {
  static EspHardware hardware;
  static Arm arm(hardware);
  char boot[64];
  snprintf(boot, sizeof(boot), "BOOT reset: %s", resetReason());
  hardware.print(boot);
  if (!settings::begin()) hardware.print("ERR flash storage is not available");
  // Сброс шины заново занимает те же выводы, и ESP-IDF каждый раз пишет о конфликте с самим собой.
  esp_log_level_set("i2c.common", ESP_LOG_ERROR);
  hardware.pca.begin(CONFIG_ROBOARM_I2C_SDA, CONFIG_ROBOARM_I2C_SCL, CONFIG_ROBOARM_PCA9685_ADDRESS,
                     CONFIG_ROBOARM_PCA9685_OSC_HZ);
  hardware.beginBoard();
  hardware.print(hardware.board ? "BOARD roboarm-ctrl" : "BOARD none: no current limits, no emergency stop input");
  hardware.fingers.begin(CONFIG_ROBOARM_TOUCH_SDA, CONFIG_ROBOARM_TOUCH_SCL);
  arm.begin();

  ESP_ERROR_CHECK(esp_task_wdt_add(nullptr));
  TickType_t wake = xTaskGetTickCount();
  for (;;) {
    esp_task_wdt_reset();
    Line line;
    while (xQueueReceive(lines, &line, 0) == pdTRUE) arm.handle(line.text);
    arm.tick(0.02f);
    // Долгая команда не должна вызывать серию догоняющих шагов: серво получили бы рывок.
    if (xTaskDelayUntil(&wake, PERIOD) == pdFALSE) wake = xTaskGetTickCount();
  }
}

bool isStop(const char* text) {
  while (*text == ' ') text++;
  return strncasecmp(text, "STOP", 4) == 0;
}

void submit(const Line& line) {
  if (isStop(line.text)) {  // STOP отменяет всё, что ждёт в очереди
    xQueueReset(lines);
    xQueueSendToFront(lines, &line, portMAX_DELAY);
  } else if (xQueueSend(lines, &line, 0) != pdTRUE) {
    constexpr char BUSY[] = "ERR busy\r\n";
    uart_write_bytes(UART, BUSY, sizeof(BUSY) - 1);
  }
}
}  // namespace

extern "C" void app_main() {
  ESP_ERROR_CHECK(uart_driver_install(UART, 512, 2048, 0, nullptr, 0));
  uart_vfs_dev_use_driver(UART);
  lines = xQueueCreate(8, sizeof(Line));
  configASSERT(lines);
  const BaseType_t created = xTaskCreatePinnedToCore(controlTask, "control", 8192, nullptr, 10, nullptr, 1);
  configASSERT(created == pdPASS);

  Line line = {};
  size_t length = 0;
  bool tooLong = false;
  for (;;) {
    char c;
    if (uart_read_bytes(UART, &c, 1, portMAX_DELAY) != 1) continue;
    if (c != '\n' && c != '\r') {
      if (length < sizeof(line.text) - 1) line.text[length++] = c;
      else tooLong = true;
      continue;
    }
    line.text[length] = 0;
    if (tooLong) {
      constexpr char LONG_LINE[] = "ERR line is too long\r\n";
      uart_write_bytes(UART, LONG_LINE, sizeof(LONG_LINE) - 1);
    } else if (length > 0) {
      submit(line);
    }
    length = 0;
    tooLong = false;
  }
}
