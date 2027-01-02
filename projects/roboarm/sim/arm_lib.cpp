// The firmware core as a shared library: commands go in as text, pulses come out, currents go back in.
#include <cstring>
#include <string>

#include "arm.hpp"

namespace {
struct Bench : Hardware {
  float us[CHANNELS] = {};
  bool on[CHANNELS] = {}, rail = false;
  Power power{{}, 6.0f, false};
  FingerField field[FINGERS] = {};
  bool fingers = false;
  std::string log;

  DriverStatus driverStatus() override { return DriverStatus::OUTPUTS_OFF; }
  bool resetDriver() override { memset(on, 0, sizeof(on)); return true; }
  bool writePulses(const float* u, const bool* e) override {
    memcpy(us, u, sizeof(us));
    memcpy(on, e, sizeof(on));
    return true;
  }
  bool loadCalibration(Calibration&) override { return false; }
  bool saveCalibration(const Calibration&) override { return true; }
  bool loadPose(SavedPose&) override { return false; }
  bool savePose(const SavedPose&) override { return true; }
  void print(const char* line) override { log += line; log += "\n"; }
  void setRail(bool v) override { rail = v; }
  bool readPower(Power& p) override { p = power; return true; }
  bool readTouch(FingerField (&f)[FINGERS]) override { memcpy(f, field, sizeof(f)); return fingers; }
  bool saveTouch(const TouchCalib&) override { return true; }
};
struct Rig { Bench hw; Arm arm{hw}; };
}  // namespace

extern "C" {
void* rig_new() { Rig* r = new Rig; r->arm.begin(); return r; }
void rig_send(void* r, const char* line) { static_cast<Rig*>(r)->arm.handle(line); }
int rig_tick(void* p, float dt, const float* amps, float volts, const float* field, float* us, float* q) {  // field: 2 x 3 mT or null; returns the state
  Rig* r = static_cast<Rig*>(p);
  memcpy(r->hw.power.amps, amps, sizeof(r->hw.power.amps));
  r->hw.power.volts = volts;
  r->hw.fingers = field;
  if (field) memcpy(r->hw.field, field, sizeof(r->hw.field));
  r->arm.tick(dt);
  for (int i = 0; i < CHANNELS; i++) us[i] = r->hw.rail && r->hw.on[i] ? r->hw.us[i] : 0;
  memcpy(q, r->arm.q(), 6 * sizeof(float));
  return int(r->arm.state());
}
const char* rig_log(void* p) {
  static std::string last;
  last = static_cast<Rig*>(p)->hw.log;
  static_cast<Rig*>(p)->hw.log.clear();
  return last.c_str();
}
}
