// Лимиты суставов и запретные зоны (docs/safety-limits.html).
#pragma once
#include "calibration.hpp"

// −1 — все углы в пределах, иначе индекс первого сустава за лимитом.
int findLimitViolation(const Calibration& calibration, const float q[6]);

// Запас кисти и углов схвата до стола и корпуса базы, м. Отрицательный — точка в запретной зоне.
float clearance(const float q[6]);
