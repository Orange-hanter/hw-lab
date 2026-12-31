#include "kinematics.hpp"

#include <cmath>

#include "robot_model.hpp"

using namespace robot;

namespace {
constexpr float PI = 3.14159265f;

Mat3 mul(const Mat3& a, const Mat3& b) {
  Mat3 c;
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++) c.m[i][j] = a.m[i][0] * b.m[0][j] + a.m[i][1] * b.m[1][j] + a.m[i][2] * b.m[2][j];
  return c;
}
Mat3 transpose(const Mat3& a) {
  Mat3 t;
  for (int i = 0; i < 3; i++)
    for (int j = 0; j < 3; j++) t.m[i][j] = a.m[j][i];
  return t;
}
Mat3 rotX(float a) { float c = cosf(a), s = sinf(a); return {{{1, 0, 0}, {0, c, -s}, {0, s, c}}}; }
Mat3 rotZ(float a) { float c = cosf(a), s = sinf(a); return {{{c, -s, 0}, {s, c, 0}, {0, 0, 1}}}; }
Mat3 pitchUp(float a) { float c = cosf(a), s = sinf(a); return {{{c, 0, -s}, {0, 1, 0}, {s, 0, c}}}; }

float azimuthOf(const Vec3& p) { return hypotf(p.x, p.y) < 1e-5f ? 0.0f : atan2f(p.y, p.x); }
Mat3 toolRotation(const ToolTarget& t) { return mul(mul(rotZ(azimuthOf(t.p) + t.yaw), pitchUp(t.phi)), rotX(t.roll)); }
Vec3 alongTool(const Vec3& p, const Mat3& R, float d) {
  return {p.x + d * R.m[0][0], p.y + d * R.m[1][0], p.z + d * R.m[2][0]};
}
}  // namespace

float wrapPi(float a) { return atan2f(sinf(a), cosf(a)); }

Pose forwardKinematics(const float q[6]) {
  const float t23 = q[1] + q[2];
  const float r = L2 * cosf(q[1]) + L3 * cosf(t23);
  const float z = L2 * sinf(q[1]) + L3 * sinf(t23);
  Mat3 R = mul(rotZ(q[0]), pitchUp(t23));
  R = mul(mul(mul(R, rotX(q[3])), pitchUp(q[4])), rotX(q[5]));
  const Vec3 wrist = {r * cosf(q[0]), r * sinf(q[0]), L1 + z};
  return {alongTool(wrist, R, L4), wrist, R};
}

ToolTarget toolFromPose(const Pose& pose) {
  const Mat3& R = pose.R;
  const float horizontal = hypotf(R.m[0][0], R.m[1][0]);
  const float azimuth = azimuthOf(pose.p);
  const float phi = atan2f(R.m[2][0], horizontal);
  const float heading = horizontal < 1e-5f ? azimuth : atan2f(R.m[1][0], R.m[0][0]);
  const Mat3 rest = mul(transpose(mul(rotZ(heading), pitchUp(phi))), R);
  return {pose.p, phi, wrapPi(heading - azimuth), atan2f(rest.m[2][1], rest.m[1][1])};
}

float wristDistance(const ToolTarget& t) {
  const Vec3 w = alongTool(t.p, toolRotation(t), -L4);
  return hypotf(hypotf(w.x, w.y), w.z - L1);
}

bool solveIK(const ToolTarget& t, bool elbowUp, const float qNow[6], float q[6]) {
  const Mat3 R = toolRotation(t);
  const Vec3 w = alongTool(t.p, R, -L4);
  const float r = hypotf(w.x, w.y);
  const float z = w.z - L1;

  float c3 = (r * r + z * z - L2 * L2 - L3 * L3) / (2 * L2 * L3);
  if (!(fabsf(c3) <= 1.0f + 1e-3f)) return false;  // сюда же попадает NaN
  c3 = fmaxf(-1.0f, fminf(1.0f, c3));

  q[0] = r > 1e-5f ? atan2f(w.y, w.x) : qNow[0];
  q[2] = elbowUp ? -acosf(c3) : acosf(c3);
  q[1] = wrapPi(atan2f(z, r) - atan2f(L3 * sinf(q[2]), L2 + L3 * c3));

  const Mat3 k = mul(transpose(mul(rotZ(q[0]), pitchUp(q[1] + q[2]))), R);
  const float s5 = hypotf(k.m[1][0], k.m[2][0]);
  if (s5 < 0.01f && k.m[0][0] > 0) {  // оси θ4 и θ6 совпали: θ4 оставляем на месте
    q[3] = qNow[3];
    q[4] = 0;
    q[5] = wrapPi(atan2f(k.m[2][1], k.m[1][1]) - qNow[3]);
    return true;
  }
  q[3] = atan2f(-k.m[1][0], k.m[2][0]);
  q[4] = atan2f(s5, k.m[0][0]);
  q[5] = atan2f(-k.m[0][1], -k.m[0][2]);
  if (fabsf(q[3]) > PI / 2) {  // второе решение кисти: θ4 остаётся в ±90°
    q[3] = wrapPi(q[3] + PI);
    q[4] = -q[4];
    q[5] = wrapPi(q[5] + PI);
  }
  return true;
}

void gravityTorques(const float q[6], float payloadKg, float g[6]) {
  constexpr float G = 9.81f;
  const float c23 = cosf(q[1] + q[2]), s23 = sinf(q[1] + q[2]);
  const float c4 = cosf(q[3]), c5 = cosf(q[4]), s5 = sinf(q[4]);
  const float A = LEVER_A + payloadKg * L2, B = LEVER_B + payloadKg * L3, C = LEVER_C + payloadKg * L4;
  const float tool = C * (c23 * c5 - s23 * c4 * s5);
  g[0] = 0;
  g[1] = G * (A * cosf(q[1]) + B * c23 + tool);
  g[2] = G * (B * c23 + tool);
  g[3] = -G * C * c23 * sinf(q[3]) * s5;
  g[4] = G * C * (c23 * c4 * c5 - s23 * s5);
  g[5] = 0;
}
