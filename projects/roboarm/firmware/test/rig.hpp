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

