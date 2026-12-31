#include "safety.hpp"

#include <cmath>

#include "kinematics.hpp"
#include "robot_model.hpp"

using namespace robot;

namespace {
float pointClearance(const Vec3& p, float table) {
  const float outsideBase = fmaxf(hypotf(p.x, p.y) - BASE_RADIUS, p.z - BASE_HEIGHT);
  return fminf(p.z - table, outsideBase);
}
}  // namespace

int findLimitViolation(const Calibration& c, const float q[6]) {
  constexpr float EPS = 1e-3f;
  for (int i = 0; i < 6; i++) {
    if (!(q[i] >= c.joints[i].min - EPS && q[i] <= c.joints[i].max + EPS)) return i;
  }
  return -1;
}

float clearance(const float q[6]) {
  const Pose pose = forwardKinematics(q);
  float worst = pointClearance(pose.wrist, WRIST_LOW);
  for (const ToolPoint& t : TOOL_POINTS) {
    float p[3];
    for (int i = 0; i < 3; i++) p[i] = pose.R.m[i][0] * t.x + pose.R.m[i][1] * t.y + pose.R.m[i][2] * t.z;
    worst = fminf(worst, pointClearance({pose.wrist.x + p[0], pose.wrist.y + p[1], pose.wrist.z + p[2]}, t.table));
  }
  return worst;
}
