// Перевод «угол модели ↔ импульс серво». Единственное место, где радианы встречаются с микросекундами.
#pragma once

inline constexpr float PULSE_MIN = 500, PULSE_MAX = 2500;  // мкс, общий предел хобби-серво

struct JointCalib {
  float pulseZero;  // мкс при θ = 0
  float usPerRad;
  float sign;       // +1 или −1
  float min, max;   // рад, безопасный ход в собранной руке
};

struct Calibration {
  JointCalib joints[6];
  float gripClosed, gripOpen;  // мкс
  bool confirmed;              // ставит CAL SAVE; до этого доступны только малые шаги одним суставом
};

Calibration defaultCalibration();
float angleToPulse(const JointCalib& joint, float theta);
float pulseToAngle(const JointCalib& joint, float pulse);

// 0 — калибровка годится; 1..6 — номер сустава, у которого импульсы на краях хода вне 500–2500 мкс
// или лимиты шире паспортных; 7 — неверные импульсы схвата.
int findCalibrationError(const Calibration& calibration);
