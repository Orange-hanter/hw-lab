// FK, IK и гравитация. Метры и радианы. Вывод формул: docs/forward-kinematics.html,
// docs/inverse-kinematics.html, docs/mechanics-dynamics.html.
#pragma once

struct Vec3 { float x, y, z; };
struct Mat3 { float m[3][3]; };

struct Pose {
  Vec3 p;      // TCP
  Vec3 wrist;  // центр кисти
  Mat3 R;      // первый столбец — направление инструмента
};

struct ToolTarget {
  Vec3 p;
  float phi, yaw, roll;  // yaw отсчитывается от направления «ось базы → TCP»
};

float wrapPi(float a);
Pose forwardKinematics(const float q[6]);
ToolTarget toolFromPose(const Pose& pose);

// Расстояние от оси плеча до центра кисти для этой цели: по нему видно, достижима ли она.
float wristDistance(const ToolTarget& target);

// false — центр кисти вне кольца достижимости. Лимиты суставов здесь не проверяются.
bool solveIK(const ToolTarget& target, bool elbowUp, const float qNow[6], float q[6]);

// Удерживающие моменты θ2..θ5 в g[1]..g[4]; g[0] и g[5] равны нулю.
void gravityTorques(const float q[6], float payloadKg, float g[6]);
