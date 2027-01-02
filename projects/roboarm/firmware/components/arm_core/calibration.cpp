#include "calibration.hpp"

#include <cmath>

#include "robot_model.hpp"

Calibration defaultCalibration() {
  Calibration c{};
  for (int i = 0; i < 6; i++) {
    // 1500 мкс в нуле и 2000 мкс на 180° — стартовая гипотеза, а не измерение.
    c.joints[i] = {1500, 2000 / 3.14159265f, 1, robot::JOINTS[i].min, robot::JOINTS[i].max};
  }
  c.gripClosed = 1200;
  c.gripOpen = 1800;
  c.confirmed = false;
  return c;
}

float angleToPulse(const JointCalib& j, float theta) { return j.pulseZero + j.sign * theta * j.usPerRad; }
float pulseToAngle(const JointCalib& j, float pulse) { return (pulse - j.pulseZero) / (j.sign * j.usPerRad); }

int findCalibrationError(const Calibration& c) {
  // Условия записаны через «ок», а не через «ошибка»: NaN из повреждённой памяти тоже не пройдёт.
  auto pulseOk = [](float p) { return p >= PULSE_MIN - 1 && p <= PULSE_MAX + 1; };
  for (int i = 0; i < 6; i++) {
    const JointCalib& j = c.joints[i];
    const bool ok = fabsf(j.sign) == 1.0f && j.usPerRad >= 200 && j.usPerRad <= 1500 && j.min < j.max &&
                    j.min >= robot::JOINTS[i].min - 1e-3f && j.max <= robot::JOINTS[i].max + 1e-3f &&
                    pulseOk(angleToPulse(j, j.min)) && pulseOk(angleToPulse(j, j.max));
    if (!ok) return i + 1;
  }
  return pulseOk(c.gripClosed) && pulseOk(c.gripOpen) && c.gripClosed != c.gripOpen ? 0 : 7;
}
