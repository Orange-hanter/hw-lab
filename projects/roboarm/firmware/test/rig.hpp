// Общее для course_test и arm_test: счётчик ошибок, железо в памяти и рука на нём.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "arm.hpp"
#include "kinematics.hpp"
#include "robot_model.hpp"
#include "safety.hpp"

static int failures = 0;
#define CHECK(condition) check((condition), #condition, __LINE__, "")
#define CHECK_MSG(condition, message) check((condition), #condition, __LINE__, (message))
static void check(bool ok, const char* text, int line, const std::string& message) {
  if (ok) return;
  if (++failures <= 20) printf("%s:%d: %s %s\n", TEST_FILE, line, text, message.c_str());
}
static constexpr float DEG = 3.14159265f / 180;
static constexpr float DT = 0.02f;

// Память и драйвер в оперативке; prev — импульсы предыдущей записи, чтобы ловить рывки.
struct Fake : Hardware {
  DriverStatus status = DriverStatus::OUTPUTS_OFF;
  bool writeOk = true, hasCal = false, hasPose = false;
  Calibration cal{};
  SavedPose pose{};
  std::vector<std::string> out;
  float us[CHANNELS] = {};
  bool on[CHANNELS] = {};
  float maxStep = 0;
  int resets = 0;

  DriverStatus driverStatus() override { return status; }
  bool resetDriver() override {
    resets++;
    memset(on, 0, sizeof(on));
    return writeOk;
  }
  bool writePulses(const float* u, const bool* enabled) override {
    if (!writeOk) return false;
    for (int i = 0; i < CHANNELS; i++) {
      CHECK(u[i] >= PULSE_MIN && u[i] <= PULSE_MAX);
      if (on[i] && enabled[i]) maxStep = fmaxf(maxStep, fabsf(u[i] - us[i]));
      us[i] = u[i];
      on[i] = enabled[i];
    }
    return true;
  }
  bool loadCalibration(Calibration& c) override { if (hasCal) c = cal; return hasCal; }
  bool saveCalibration(const Calibration& c) override { cal = c; return hasCal = true; }
  bool loadPose(SavedPose& p) override { if (hasPose) p = pose; return hasPose; }
  bool savePose(const SavedPose& p) override { pose = p; return hasPose = true; }
  void print(const char* line) override { out.push_back(line); }
  Power power{{}, 6.0f, false};
  bool board = false, rail = false;
  void setRail(bool on) override { rail = on; }
  bool readPower(Power& p) override { if (board) p = power; return board; }
  // Пальцы: предмет ширины object со сдвигом off от середины, мм; stiff — его жёсткость, Н/мм; side — сдвиг, Н.
  bool fingers = false;
  float object = 0, off = 0, stiff = 1e6f, side = 0, rest = 18;
  TouchCalib touchCal{};
  bool hasTouch = false;
  static float force(float x) { return x <= 0 ? 0 : robot::TOUCH_STIFF * (x + robot::TOUCH_CUBIC * x * x * x); }  // Н от м
  float gap() const { return (us[6] - 1200) / 600 * robot::GRIP_WIDTH * 1000; }                                   // мм
  float press(int finger) const {                                                                                  // ход накладки, м
    const float deep = object / 2 + (finger == 0 ? off : -off) - gap() / 2;  // мм, накладка и предмет вместе
    if (object <= 0 || deep <= 0) return 0;
    float lo = 0, hi = deep;
    for (int i = 0; i < 40; i++) {
      const float x = (lo + hi) / 2;
      (force(x / 1000) < stiff * (deep - x) ? lo : hi) = x;
    }
    return fminf(lo, 0.7f) / 1000;
  }
  bool readTouch(FingerField (&f)[FINGERS]) override {
    if (!fingers) return false;
    const float d = robot::TOUCH_CROSS_D + gap() / 1000, cross = robot::TOUCH_CROSS / (d * d * d);
    for (int i = 0; i < FINGERS; i++) {
      const float k = 1 - press(i) / robot::TOUCH_TRAVEL, z = rest / (k * k * k);
      f[i] = {z * (0.05f + side / robot::TOUCH_SHEAR), z * -0.03f, z - cross * rest};
    }
    return true;
  }
  bool loadTouch(TouchCalib& c) override { if (hasTouch) c = touchCal; return hasTouch; }
  bool saveTouch(const TouchCalib& c) override { touchCal = c; return hasTouch = true; }
  bool said(const char* part) const {
    for (const std::string& s : out) if (s.find(part) != std::string::npos) return true;
    return false;
  }
  int active() const { int n = 0; for (bool b : on) n += b; return n; }
};

struct Rig {
  Fake hw;
  Arm arm{hw};
  std::string send(const char* line) {
    hw.out.clear();
    arm.handle(line);
    return hw.out.empty() ? "" : hw.out.back();
  }
  void run(float seconds) { for (float t = 0; t < seconds; t += DT) arm.tick(DT); }
  bool finish(float limit = 120) {
    for (float t = 0; t < limit && arm.state() == State::MOVING; t += DT) arm.tick(DT);
    return arm.state() == State::IDLE;
  }
  void ready() {
    arm.begin();
    send("ENABLE ZERO");
    run(3);
    send("CAL SAVE");
  }
};
static bool has(const std::string& text, const char* part) { return text.find(part) != std::string::npos; }

static void expect(Rig& rig, const char* line, const char* part, int source) {
  const std::string answer = rig.send(line);
  check(has(answer, part), line, source, "-> " + answer);
}
#define EXPECT(rig, line, part) expect(rig, line, part, __LINE__)

