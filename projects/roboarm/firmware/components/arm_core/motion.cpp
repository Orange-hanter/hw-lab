#include "motion.hpp"

#include <cmath>
#include <cstring>

#include "safety.hpp"

namespace {
constexpr float MAX_SPEED = 1.5f;       // рад/с при SPEED 1
constexpr float MAX_ACCEL = 4.0f;       // рад/с² при SPEED 1
constexpr float MAX_TCP_SPEED = 0.15f;  // м/с при SPEED 1
constexpr float MAX_JUMP = 0.35f;       // рад между соседними точками прямой: сингулярность или смена ветви
constexpr float PEAK_V = 1.875f, PEAK_A = 5.7735f;  // пики производных smoothStep5

float lerp(float a, float b, float u) { return a + (b - a) * u; }
ToolTarget lerpTool(const ToolTarget& a, const ToolTarget& b, float u) {
  return {{lerp(a.p.x, b.p.x, u), lerp(a.p.y, b.p.y, u), lerp(a.p.z, b.p.z, u)},
          lerp(a.phi, b.phi, u), lerp(a.yaw, b.yaw, u), lerp(a.roll, b.roll, u)};
}
float durationFor(float maxDelta, float speed) {
  return fmaxf(PEAK_V * maxDelta / MAX_SPEED, sqrtf(PEAK_A * maxDelta / MAX_ACCEL)) / speed;
}
// Из запретной зоны можно только выходить: запас не должен становиться хуже, чем на старте.
bool clearEnough(const float q[6], float startClearance) {
  return clearance(q) >= fminf(0.0f, startClearance) - 1e-4f;
}
}  // namespace

float smoothStep5(float s) { return s * s * s * (10 + s * (-15 + 6 * s)); }

PlanResult planJoints(const Calibration& c, const float from[6], const float to[6], float speed, Move& move) {
  if (int j = findLimitViolation(c, to); j >= 0) return {PlanError::JOINT_LIMIT, j, 1};
  constexpr int STEPS = 50;
  const float start = clearance(from);
  float maxDelta = 0;
  for (int i = 0; i < 6; i++) maxDelta = fmaxf(maxDelta, fabsf(to[i] - from[i]));
  for (int k = 1; k <= STEPS; k++) {
    const float u = float(k) / STEPS;
    float q[6];
    for (int i = 0; i < 6; i++) q[i] = lerp(from[i], to[i], u);
    if (!clearEnough(q, start)) return {PlanError::KEEP_OUT, 0, u};
  }
  move = {};
  memcpy(move.from, from, sizeof(move.from));
  memcpy(move.to, to, sizeof(move.to));
  move.duration = durationFor(maxDelta, speed);
  return {PlanError::NONE, 0, 0};
}

PlanResult planLine(const Calibration& c, const float from[6], const ToolTarget& to, float speed, Move& move) {
  Move m{};
  m.line = true;
  m.elbowUp = from[2] <= 0;  // ветвь локтя на прямой не меняется
  memcpy(m.from, from, sizeof(m.from));
  m.toolFrom = toolFromPose(forwardKinematics(from));
  m.toolTo = to;
  // Рысканье и крен — короткой дорогой, без лишнего оборота.
  m.toolTo.yaw = m.toolFrom.yaw + wrapPi(to.yaw - m.toolFrom.yaw);
  m.toolTo.roll = m.toolFrom.roll + wrapPi(to.roll - m.toolFrom.roll);

  const Vec3 a = m.toolFrom.p, b = to.p;
  const float length = hypotf(hypotf(b.x - a.x, b.y - a.y), b.z - a.z);
  const int steps = int(fminf(200, fmaxf(40, length / 0.002f)));
  const float start = clearance(from);
  float prev[6], q[6], fastest = 0;
  memcpy(prev, from, sizeof(prev));
  for (int k = 0; k <= steps; k++) {
    const float u = float(k) / steps;
    if (!solveIK(lerpTool(m.toolFrom, m.toolTo, u), m.elbowUp, prev, q)) return {PlanError::UNREACHABLE, 0, u};
    for (int i = 0; i < 6; i++) {
      const float d = fabsf(q[i] - prev[i]);
      if (!(d <= MAX_JUMP)) return {PlanError::JUMP, i, u};
      if (k > 0) fastest = fmaxf(fastest, d * steps);
    }
    if (k > 0) {
      if (int j = findLimitViolation(c, q); j >= 0) return {PlanError::JOINT_LIMIT, j, u};
      if (!clearEnough(q, start)) return {PlanError::KEEP_OUT, 0, u};
    }
    memcpy(prev, q, sizeof(prev));
  }
  m.duration = fmaxf(durationFor(fastest, speed), PEAK_V * length / MAX_TCP_SPEED / speed);
  move = m;
  return {PlanError::NONE, 0, 0};
}

bool stepMove(Move& m, float dt, float q[6]) {
  m.elapsed += dt;
  const float u = finished(m) ? 1.0f : smoothStep5(m.elapsed / m.duration);
  if (!m.line) {
    for (int i = 0; i < 6; i++) q[i] = lerp(m.from[i], m.to[i], u);
    return true;
  }
  float next[6];
  if (!solveIK(lerpTool(m.toolFrom, m.toolTo, u), m.elbowUp, q, next)) return false;
  for (int i = 0; i < 6; i++)
    if (!(fabsf(next[i] - q[i]) <= MAX_JUMP)) return false;
  memcpy(q, next, sizeof(next));
  return true;
}
