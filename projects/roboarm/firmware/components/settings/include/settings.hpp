// Калибровка и последняя поза во флеш-памяти (NVS). Переживают перепрошивку приложения.
#pragma once
#include "arm.hpp"

namespace settings {
bool begin();
bool load(Calibration& calibration);
bool save(const Calibration& calibration);
bool load(SavedPose& pose);
bool save(const SavedPose& pose);
bool load(TouchCalib& touch);
bool save(const TouchCalib& touch);
}  // namespace settings
