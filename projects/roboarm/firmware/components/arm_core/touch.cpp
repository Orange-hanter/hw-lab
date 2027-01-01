#include "touch.hpp"

#include <cmath>

#include "robot_model.hpp"

namespace {
constexpr float FIELD_MIN = 6;  // мТл: меньше — магнита нет или он другой стороной
constexpr float REST_DRIFT = 0.05f;  // доля поля покоя; 5 % — это накладка, вдавленная на 0,05 мм
constexpr float SHAKE = 0.5f;   // мТл: разброс за время нуля, при котором палец явно трогают

// Доля поля покоя соседнего магнита, которую он отнимает у датчика.
float cross(float gap) {
  const float d = robot::TOUCH_CROSS_D + fmaxf(gap, 0);
  return robot::TOUCH_CROSS / (d * d * d);
}
}  // namespace

bool touchCalibOk(const TouchCalib& c) {
  for (float g : c.gain)
    if (!(g >= 0.2f && g <= 5)) return false;  // NaN тоже не пройдёт
  for (float b : c.rest)
    if (!(b >= 0 && b < 300)) return false;
  return true;
}

void Touch::addZero(const FingerField (&f)[FINGERS], float gap) {
  if (samples_ == 0) {
    gapSum_ = 0;
    for (int i = 0; i < FINGERS; i++) {
      for (float& s : sum_[i]) s = 0;
      low_[i] = high_[i] = f[i].z;
    }
  }
  for (int i = 0; i < FINGERS; i++) {
    sum_[i][0] += f[i].x;
    sum_[i][1] += f[i].y;
    sum_[i][2] += f[i].z;
    low_[i] = fminf(low_[i], f[i].z);
    high_[i] = fmaxf(high_[i], f[i].z);
  }
  gapSum_ += gap;
  samples_++;
}

ZeroResult Touch::finishZero(int& finger, bool compare) {
  const int n = samples_;
  samples_ = 0;
  for (finger = 0; finger < FINGERS; finger++) {
    if (!(n > 0 && sum_[finger][2] / n > FIELD_MIN)) return ZeroResult::NO_MAGNET;
    if (high_[finger] - low_[finger] > SHAKE) return ZeroResult::SHAKING;
  }
  const float c = cross(gapSum_ / n);
  float rest[FINGERS];
  for (int i = 0; i < FINGERS; i++) rest[i] = (sum_[i][2] + c * sum_[1 - i][2]) / n / (1 - c * c);
  for (finger = 0; compare && finger < FINGERS; finger++)
    if (calib.rest[finger] > 0 && fabsf(rest[finger] / calib.rest[finger] - 1) > REST_DRIFT) return ZeroResult::PRESSED;
  for (int i = 0; i < FINGERS; i++) {
    rest_[i] = rest[i];
    ratioX_[i] = sum_[i][0] / n / rest_[i];
    ratioY_[i] = sum_[i][1] / n / rest_[i];
  }
  zeroed_ = true;
  return ZeroResult::OK;
}

void Touch::update(const FingerField (&f)[FINGERS], float gap) {
  if (!zeroed_) return;
  const float c = cross(gap);
  for (int i = 0; i < FINGERS; i++) {
    const float z = fmaxf(f[i].z + c * rest_[1 - i], 1);
    const float x = robot::TOUCH_TRAVEL * (1 - cbrtf(rest_[i] / z));
    travel_[i] = x;
    force_[i].normal = calib.gain[i] * robot::TOUCH_STIFF * (x + robot::TOUCH_CUBIC * x * x * x);
    force_[i].shear = calib.gain[i] * robot::TOUCH_SHEAR * hypotf(f[i].x / z - ratioX_[i], f[i].y / z - ratioY_[i]);
  }
}
