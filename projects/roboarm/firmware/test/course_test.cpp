#define TEST_FILE "course_test.cpp"
#include "rig.hpp"

static float angleBetween(const Mat3& a, const Mat3& b) {
  float trace = 0;
  for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) trace += a.m[i][j] * b.m[i][j];
  return acosf(fmaxf(-1, fminf(1, (trace - 1) / 2)));
}

static void testReference(const char* path) {
  FILE* file = fopen(path, "r");
  CHECK(file);
  if (!file) return;
  int rows = 0;
  float v[22];
  for (;; rows++) {
    int n = 0;
    while (n < 22 && fscanf(file, "%f", &v[n]) == 1) n++;
    if (n < 22) break;
    const Pose pose = forwardKinematics(v);
    const float dp = hypotf(hypotf(pose.p.x * 1000 - v[6], pose.p.y * 1000 - v[7]), pose.p.z * 1000 - v[8]);
    CHECK_MSG(dp < 0.01f, "FK, мм: " + std::to_string(dp));
    for (int i = 0; i < 9; i++) CHECK(fabsf(pose.R.m[i / 3][i % 3] - v[9 + i]) < 1e-5f);
    float g[6];
    gravityTorques(v, 0.2f, g);
    for (int i = 0; i < 4; i++) CHECK(fabsf(g[i + 1] - v[18 + i]) < 1e-4f);

    // IK обязана вернуть позу. Центр кисти позади базы при θ1 в ±90° — отдельная ветвь, её прошивка не ищет.
    const float r = robot::L2 * cosf(v[1]) + robot::L3 * cosf(v[1] + v[2]);
    if (r < 1e-3f) continue;
    float q[6];
    const bool solved = solveIK(toolFromPose(pose), v[2] <= 0, v, q);
    CHECK(solved);
    if (!solved) continue;
    const Pose back = forwardKinematics(q);
    const float e = hypotf(hypotf(back.p.x - pose.p.x, back.p.y - pose.p.y), back.p.z - pose.p.z) * 1000;
    CHECK_MSG(e < 0.7f, "IK, мм: " + std::to_string(e));       // порог сингулярности s5 < 0.01 даёт до 0.6 мм
    CHECK(angleBetween(back.R, pose.R) < 0.012f);
  }
  fclose(file);
  CHECK(rows == 2000);
}

static void testLessonExample() {
  Rig rig;
  rig.ready();
  EXPECT(rig, "IK 200 0 120 0 0 0", "OK moving");
  CHECK(rig.finish());
  const float expected[6] = {0, 53.65f, -88.71f, 0, 35.06f, 0};
  for (int i = 0; i < 6; i++) CHECK(fabsf(rig.arm.q()[i] / DEG - expected[i]) < 0.02f);
  CHECK(has(rig.send("FK"), "x=200.0 y=0.0 z=120.0"));
}

static void testRefusals() {
  Rig rig;
  rig.ready();
  float before[6];
  memcpy(before, rig.arm.q(), sizeof(before));
  for (const char* line : {"IK 1000 0 90 0 0 0", "IK nan 0 90 0 0 0", "IK 200 0", "IK 200 0 120 0 0 0 0", "IK 2x 0 90 0 0 0",
                           "Q 0 95 0 0 0 0", "Q 0 0 -80 0 0 0", "J 7 1", "J 0 1", "J 1.5 1", "J 1 inf", "SPEED 0", "SPEED 2", "SPEED nan", "GRAVITY nan",
                           "ELBOW 3", "GRIP 26", "GRIP -1", "CAL ZERO 9 1500", "CAL SIGN 1 0", "CAL LIMIT 2 -45 10",
                           "PULSE 1 400", "PULSE 1 1900", "ENABLE ZERO", "RESUME", "WAT", "1 2 3 4 5 6 7 8 9 10"}) {
    const std::string answer = rig.send(line);
    CHECK_MSG(answer.rfind("ERR", 0) == 0, std::string(line) + " -> " + answer);
    CHECK(rig.arm.state() == State::IDLE);
  }
  rig.run(1);
  CHECK(memcmp(before, rig.arm.q(), sizeof(before)) == 0);
  CHECK(has(rig.send("Q 0 0 -80 0 0 0"), "table"));  // прямое плечо и согнутый локоть бьют в стол
  CHECK(rig.send("") == "");
  CHECK(rig.send("ping\r") == "PONG");
}

static void testStartup() {
  Rig rig;
  rig.arm.begin();
  CHECK(rig.arm.state() == State::DISABLED);
  rig.run(1);
  CHECK(rig.hw.active() == 0);  // без команды импульсов нет
  CHECK(has(rig.send("J 1 5"), "ERR"));
  CHECK(has(rig.send("ENABLE LAST"), "ERR"));  // сохранённой позы ещё нет
  rig.send("ENABLE ZERO");
  rig.run(0.05f);
  CHECK(rig.hw.active() == 1);  // каналы включаются по одному
  rig.send("STOP");
  rig.run(2);
  CHECK(rig.hw.active() == 1);
  rig.send("RESUME");
  rig.run(3);
  CHECK(rig.hw.active() == CHANNELS);
  CHECK(rig.arm.state() == State::IDLE);
  // До CAL SAVE — только малые шаги одним суставом.
  CHECK(has(rig.send("HOME"), "calibration"));
  CHECK(has(rig.send("IK 200 0 120 0 0 0"), "calibration"));
  CHECK(has(rig.send("J 1 15"), "calibration"));
  CHECK(has(rig.send("J 1 5"), "OK"));
  CHECK(rig.finish());

  Rig next;  // после снятия питания поза помнится, но рука сама не включается
  next.hw.hasPose = true;
  next.hw.pose = rig.hw.pose;
  next.arm.begin();
  CHECK(next.arm.state() == State::DISABLED);
  CHECK(has(next.send("ENABLE"), "ENABLE LAST"));
  next.send("ENABLE LAST");
  next.run(3);
  CHECK(fabsf(next.arm.q()[0] / DEG - 5) < 0.01f);
}

static void testFaultKeepsTorque() {
  Rig rig;
  rig.hw.status = DriverStatus::OUTPUTS_ACTIVE;
  rig.arm.begin();
  CHECK(rig.arm.state() == State::FAULT);
  rig.run(1);
  for (const char* line : {"ENABLE ZERO", "HOME", "J 1 5", "GRIP 5", "STOP", "STATUS", "PULSE 1 1500", "CAL SAVE"}) rig.send(line);
  CHECK(rig.hw.resets == 0);  // момент снимает только явная команда
  rig.hw.status = DriverStatus::OUTPUTS_OFF;
  rig.send("RESUME");
  CHECK(rig.hw.resets == 1);
  CHECK(rig.arm.state() == State::DISABLED);
}

static void testDriverLoss() {
  Rig rig;
  rig.ready();
  rig.send("J 1 30");
  rig.run(0.2f);
  rig.hw.writeOk = false;
  rig.run(0.2f);
  CHECK(rig.arm.state() == State::NO_DRIVER);
  rig.hw.writeOk = true;
  rig.hw.status = DriverStatus::OUTPUTS_ACTIVE;
  rig.send("RESUME");
  CHECK(rig.arm.state() == State::FAULT);
}

static void testStopAndSpeed() {
  Rig rig;
  rig.ready();
  rig.send("SPEED 1");
  rig.hw.maxStep = 0;
  rig.send("Q 80 60 -60 70 60 -80");
  rig.run(0.5f);
  CHECK(rig.arm.state() == State::MOVING);
  rig.send("STOP");
  float held[CHANNELS];
  rig.arm.tick(DT);
  memcpy(held, rig.hw.us, sizeof(held));
  rig.run(1);
  CHECK(memcmp(held, rig.hw.us, sizeof(held)) == 0);
  CHECK(rig.hw.active() == CHANNELS);  // STOP держит позу
  CHECK(has(rig.send("HOME"), "ERR"));
  rig.send("RESUME");
  CHECK(has(rig.send("STATUS"), "TCP"));
  CHECK(has(rig.hw.out[0], "speed=0.20"));  // после STOP снова медленно
  rig.send("HOME");
  CHECK(rig.finish());
  rig.send("SPEED 1");
  rig.send("Q 90 0 0 0 0 0");
  CHECK(rig.finish());
  CHECK(rig.hw.maxStep > 15);  // полная скорость действительно достигнута
  // 1.5 рад/с · 636.6 мкс/рад · 20 мс = 19.1 мкс за цикл
  CHECK_MSG(rig.hw.maxStep < 19.5f, std::to_string(rig.hw.maxStep));
  rig.send("DISABLE");
  CHECK(rig.hw.active() == 0);
  CHECK(rig.arm.state() == State::DISABLED);
}

static void testLine() {
  Rig rig;
  rig.ready();
  rig.send("SPEED 1");
  EXPECT(rig, "IK 200 -60 150 0 0 0", "OK moving");
  CHECK(rig.finish());
  const Vec3 a = forwardKinematics(rig.arm.q()).p;
  EXPECT(rig, "LINE 200 60 150 0 0 0", "OK moving");
  rig.hw.maxStep = 0;
  float worst = 0;
  while (rig.arm.state() == State::MOVING) {
    rig.arm.tick(DT);
    const Vec3 p = forwardKinematics(rig.arm.q()).p;
    worst = fmaxf(worst, hypotf(p.x - a.x, p.z - a.z));
  }
  CHECK_MSG(worst < 0.0007f, std::to_string(worst));
  CHECK_MSG(rig.hw.maxStep < 19.5f, std::to_string(rig.hw.maxStep));
  CHECK(fabsf(forwardKinematics(rig.arm.q()).p.y - 0.060f) < 0.0007f);
  // Конец прямой ниже запаса над столом.
  EXPECT(rig, "LINE 200 0 15 -45 0 0", "table");
  CHECK(rig.arm.state() == State::IDLE);
}

static void testKeepOutExit() {
  Calibration cal = defaultCalibration();
  float low[6] = {0, -10 * DEG, -40 * DEG, 0, 0, 0}, up[6] = {0, 30 * DEG, -40 * DEG, 0, 0, 0}, lower[6];
  CHECK(clearance(low) < 0);
  const float folded[6] = {0, 90 * DEG, -90 * DEG, 0, -90 * DEG, 0};  // инструмент вниз рядом со стойкой
  CHECK(clearance(folded) > 0 && clearance(folded) < 0.02f);
  Move move;
  CHECK(planJoints(cal, low, up, 1, move).error == PlanError::NONE);  // выйти можно
  memcpy(lower, low, sizeof(lower));
  lower[1] = -15 * DEG;
  CHECK(planJoints(cal, low, lower, 1, move).error == PlanError::KEEP_OUT);  // глубже нельзя
}

static void testCalibration() {
  Rig rig;
  rig.ready();
  rig.send("PULSE 2 1540");
  rig.arm.tick(DT);
  CHECK(fabsf(rig.hw.us[1] - 1540) < 0.01f);
  rig.send("CAL ZERO 2");  // текущий импульс становится нулём, серво не двигается
  rig.arm.tick(DT);
  CHECK(fabsf(rig.hw.us[1] - 1540) < 0.01f);
  CHECK(fabsf(rig.arm.q()[1]) < 1e-4f);
  rig.send("CAL SIGN 2 -1");
  CHECK(has(rig.send("HOME"), "calibration"));
  // Ноль 1540 и ход 90° при 636.6 мкс/рад дают 540 мкс, на −20° — 1762: годится.
  EXPECT(rig, "CAL SAVE", "OK");
  rig.send("J 2 10");
  CHECK(rig.finish());
  CHECK(rig.hw.us[1] < 1540);
  rig.send("CAL ZERO 3 1700");  // 1700 + 1000 > 2500
  CHECK(has(rig.send("CAL SAVE"), "ERR item 3"));
  rig.send("CAL LIMIT 3 -90 60");
  EXPECT(rig, "CAL SAVE", "OK");

  Rig broken;
  broken.hw.hasCal = true;
  broken.hw.cal = defaultCalibration();
  broken.hw.cal.confirmed = true;
  broken.hw.cal.joints[3].usPerRad = NAN;
  broken.arm.begin();
  CHECK(has(broken.hw.out[0], "rejected"));
  broken.send("ENABLE ZERO");
  broken.run(3);
  CHECK(has(broken.send("HOME"), "calibration"));
}

static void testGripper() {
  Rig rig;
  rig.ready();
  rig.send("GRIP 0");
  rig.arm.tick(DT);
  CHECK(rig.hw.us[6] > 1700);  // не прыжком
  rig.run(2);
  CHECK(fabsf(rig.hw.us[6] - 1200) < 0.1f);
}

int main(int argc, char** argv) {
  if (argc != 2) return 2;
  testReference(argv[1]);
  testLessonExample();
  testRefusals();
  testStartup();
  testFaultKeepsTorque();
  testDriverLoss();
  testStopAndSpeed();
  testLine();
  testKeepOutExit();
  testCalibration();
  testGripper();
  if (failures) printf("ошибок: %d\n", failures);
  return failures ? 1 : 0;
}
