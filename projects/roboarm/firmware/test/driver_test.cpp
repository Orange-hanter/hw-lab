#include <algorithm>
#include <cmath>
#include <cstdio>

#include "finger_touch.hpp"
#include "pca9685.hpp"
#include "power_monitor.hpp"

static int failures = 0;
#define CHECK(condition) \
  do { if (!(condition)) { failures++; printf("driver_test.cpp:%d: %s\n", __LINE__, #condition); } } while (0)

int main() {
  Pca9685 pca;
  bool active = true;
  CHECK(pca.begin(21, 22, 0x40, 25000000));
  CHECK(pca.present());
  CHECK(pca.outputsActive(active) && !active);  // после включения питания чип спит
  CHECK(chip.writes == 0);

  CHECK(pca.reset());
  CHECK(fabsf(chip.frequency() - 50) < 0.5f);
  for (int c = 0; c < 16; c++) CHECK(!chip.active(c));
  CHECK(pca.outputsActive(active) && !active);

  // Один отсчёт — 4.88 мкс, ошибка округления не больше половины.
  for (float us : {500.f, 1500.f, 1520.f, 2500.f}) {
    CHECK(pca.writePulse(1, us));
    CHECK(chip.active(1) && !chip.active(0) && !chip.active(2));
    CHECK(fabsf(chip.pulseUs(1) - us) < 2.5f);
  }

  // Перезагрузка ESP32: чип продолжает держать серво, проверка ничего в него не пишет.
  Pca9685 rebooted;
  chip.writes = 0;
  rebooted.begin(21, 22, 0x40, 25000000);
  CHECK(rebooted.present());
  CHECK(rebooted.outputsActive(active) && active);
  CHECK(chip.writes == 0 && chip.active(1));

  // Сброс гасит каналы раньше, чем меняет частоту.
  chip.order.clear();
  CHECK(rebooted.reset());
  const auto at = [](uint8_t reg) { return std::find(chip.order.begin(), chip.order.end(), reg) - chip.order.begin(); };
  CHECK(at(0xFD) < at(0xFE));
  CHECK(!chip.active(1));

  CHECK(rebooted.writePulse(3, 1500) && chip.active(3));
  CHECK(rebooted.off(3) && !chip.active(3));

  // Плата питания: без неё молчит, с ней отдаёт амперы и вольты.
  PowerMonitor monitor;
  float amps[PowerMonitor::CHANNELS], volts, input;
  CHECK(!monitor.begin(rebooted.bus(), 0.020f, 0.005f) && !monitor.read(amps, volts, input));
  monitorsConnected = true;
  for (int c = 0; c < 8; c++) monitors[c / 3].set(c % 3, c < 7 ? 0.1f * (c + 1) * 0.020f : 3.0f * 0.005f, c < 7 ? 6.0f : 12.0f);
  monitors[1].set(1, -0.002f, 6.0f);
  CHECK(monitor.begin(rebooted.bus(), 0.020f, 0.005f));
  CHECK(monitors[2].reg[0] == 0x7227);
  CHECK(monitor.read(amps, volts, input));
  for (int c = 0; c < 7; c++) CHECK(fabsf(amps[c] - (c == 4 ? -0.1f : 0.1f * (c + 1))) < 0.0021f);
  CHECK(fabsf(amps[7] - 3) < 0.01f && fabsf(volts - 6) < 0.005f && fabsf(input - 12) < 0.005f);
  monitorsConnected = false;
  CHECK(!monitor.read(amps, volts, input));

  // Пальцы: оба чипа настроены, кадры проверены CRC, обрыв и просадка питания лечатся сами.
  FingerTouch fingers;
  float field[2][3];
  CHECK(!fingers.begin(32, 33) && !fingers.read(field));
  hallsConnected = true;
  halls[0].reg[0] = 0xB5;  // перезагрузился только ESP32: чип остался в быстром чтении
  halls[0].xyz[0] = 410, halls[0].xyz[1] = -820, halls[0].xyz[2] = 18 * 410;
  halls[1].xyz[2] = -125 * 7;
  const auto wake = [&] { int n = 1; while (!fingers.read(field) && n < 200) n++; return n; };
  CHECK(wake() <= 51);
  CHECK(fabsf(field[0][0] - 1) < 1e-3f && fabsf(field[0][1] + 2) < 1e-3f && fabsf(field[0][2] - 18) < 1e-3f && fabsf(field[1][2] + 7) < 1e-3f);
  CHECK(halls[1].reg[0] == 0xB5 && halls[1].reg[1] == 0x12 && halls[1].reg[3] == 0x03 && halls[1].reg[8] == 0x01);
  hallNoise = 2;
  CHECK(!fingers.read(field) && fingers.ready() && fingers.read(field));
  halls[1].powerOn();
  CHECK(!fingers.read(field) && wake() <= 10);
  hallsConnected = false;
  for (int i = 0; i < 20; i++) CHECK(!fingers.read(field));
  CHECK(!fingers.ready());
  hallsConnected = true;
  CHECK(wake() <= 51);
  halls[0].reg[0x0E] = 0;  // по адресу ответил чужой чип
  CHECK(!FingerTouch().begin(32, 33));

  chip.connected = false;
  CHECK(!rebooted.present() && !rebooted.writePulse(3, 1500) && !rebooted.reset() && !rebooted.outputsActive(active));
  Pca9685 unopened;
  CHECK(!unopened.present() && !unopened.writePulse(0, 1500));
  return failures ? 1 : 0;
}
