// Планирование: синхронное движение суставов и прямая TCP, оба по полиному 5-й степени
// (docs/trajectories.html). Вся траектория проверяется до первого шага.
#pragma once
#include "calibration.hpp"
#include "kinematics.hpp"

struct Move {
  bool line;     // true — TCP по прямой, false — интерполяция углов
  bool elbowUp;
  float from[6], to[6];
  ToolTarget toolFrom, toolTo;
  float duration, elapsed;  // с
};

enum class PlanError { NONE, UNREACHABLE, JOINT_LIMIT, KEEP_OUT, JUMP };
struct PlanResult {
  PlanError error;
  int joint;  // 0..5 для JOINT_LIMIT и JUMP
  float at;   // доля пути, на которой найдена ошибка
};

float smoothStep5(float s);

// speed — доля полной скорости, 0.1..1.
PlanResult planJoints(const Calibration& c, const float from[6], const float to[6], float speed, Move& move);
PlanResult planLine(const Calibration& c, const float from[6], const ToolTarget& to, float speed, Move& move);

// Продвигает движение на dt и обновляет q. false — прямая потеряла решение, q не изменён.
bool stepMove(Move& move, float dt, float q[6]);
inline bool finished(const Move& move) { return move.elapsed >= move.duration; }
