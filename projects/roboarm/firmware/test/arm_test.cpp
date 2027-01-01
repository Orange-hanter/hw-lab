#define TEST_FILE "arm_test.cpp"
#include "rig.hpp"

// Настоящие длины: FK от IK возвращает заданную позу в каждой достижимой точке сетки.
static void testRoundTrip() {
  int solved = 0;
  const float now[6] = {};
  for (float x = 0.12f; x <= 0.32f; x += 0.02f)
    for (float y = -0.2f; y <= 0.2f; y += 0.04f)
      for (float z = 0.03f; z <= 0.3f; z += 0.03f)
        for (float phi : {-90 * DEG, -45 * DEG, 0.0f, 30 * DEG})
          for (bool up : {true, false}) {
            const ToolTarget t = {{x, y, z}, phi, 0.2f, 0.4f};
            float q[6];
            if (!solveIK(t, up, now, q)) continue;
            solved++;
            const Vec3 p = forwardKinematics(q).p;
            CHECK(hypotf(hypotf(p.x - x, p.y - y), p.z - z) < 0.0007f);
          }
  CHECK(solved > 1500);
}

static void testTable() {
  const float flat[6] = {};
  CHECK(clearance(flat) > 0.02f);
  Rig rig;
  rig.ready();
  EXPECT(rig, "IK 170 0 60 -90 0 0", "OK moving");  // взять предмет со стола: схват вниз
  CHECK(rig.finish());
  EXPECT(rig, "LINE 170 0 17 -90 0 0", "OK moving");
  CHECK(rig.finish());
  EXPECT(rig, "LINE 170 0 10 -90 0 0", "table");  // пальцы на 12 мм длиннее TCP
  // Лёжа схват цепляет стол углом: с креном 90° нужно больше высоты, чем без крена.
  const float level[6] = {0, -20 * DEG, 20 * DEG, 0, -20 * DEG, 0}, rolled[6] = {0, -20 * DEG, 20 * DEG, 0, -20 * DEG, 90 * DEG};
  CHECK(clearance(level) > clearance(rolled) + 0.005f);
}

static void testRail() {
  Rig rig;
  rig.hw.board = true;
  rig.arm.begin();
  CHECK(!rig.hw.rail);  // до ENABLE серво без питания
  rig.send("ENABLE ZERO");
  CHECK(rig.hw.rail);
  rig.run(0.2f);
  CHECK(rig.hw.active() == 0);  // шина ещё заряжается
  rig.run(4);
  CHECK(rig.arm.state() == State::IDLE);
  CHECK(rig.hw.active() == CHANNELS);
  rig.send("STATUS");
  CHECK(has(rig.hw.out.back(), "POWER 6.00 V"));
  rig.send("DISABLE");
  CHECK(!rig.hw.rail);

  Rig held;  // ESP32 перезагрузилась, серво держат: питание снимает только человек
  held.hw.board = true;
  held.hw.rail = true;
  held.hw.status = DriverStatus::OUTPUTS_ACTIVE;
  held.arm.begin();
  CHECK(held.hw.rail && held.arm.state() == State::FAULT);
  held.send("RESUME");
  CHECK(!held.hw.rail);
}

static void testEmergencyStop() {
  Rig rig;
  rig.hw.board = true;
  rig.ready();
  rig.send("Q 40 30 -30 0 0 0");
  rig.run(0.5f);
  rig.hw.power.stopPressed = true;
  rig.arm.tick(DT);
  CHECK(rig.arm.state() == State::DISABLED);
  CHECK(!rig.hw.rail && rig.hw.active() == 0);
  EXPECT(rig, "ENABLE LAST", "emergency stop");
  rig.hw.power.stopPressed = false;
  EXPECT(rig, "ENABLE LAST", "OK");
}

static void testOverload() {
  Rig rig;
  rig.hw.board = true;
  rig.ready();
  const float limit = robot::JOINTS[1].currentLimit;
  rig.send("Q 40 30 -30 0 0 0");
  rig.hw.power.amps[1] = limit * 1.2f;
  rig.run(0.8f);
  CHECK(rig.arm.state() == State::MOVING);  // разгон и короткий удар проходят
  rig.run(0.4f);
  CHECK(rig.arm.state() == State::STOPPED);
  CHECK(rig.hw.active() == CHANNELS);
  rig.run(1);
  CHECK(rig.arm.state() == State::STOPPED);
  rig.run(1);
  CHECK(rig.arm.state() == State::DISABLED);  // упёрлась и греется: момент снят
  CHECK(has(rig.hw.out.back(), "overload"));

  Rig brief;
  brief.hw.board = true;
  brief.ready();
  brief.hw.power.amps[6] = robot::GRIPPER_CURRENT_LIMIT * 1.2f;
  brief.run(1.2f);
  CHECK(brief.arm.state() == State::STOPPED);
  brief.hw.power.amps[6] = 0;
  brief.run(3);
  CHECK(brief.arm.state() == State::STOPPED);  // нагрузка ушла: рука держит и ждёт RESUME
  EXPECT(brief, "RESUME", "OK");
  brief.hw.power.volts = 4.0f;
  brief.arm.tick(DT);
  CHECK(brief.arm.state() == State::DISABLED);
}

static void testTouch() {
  Rig rig;
  rig.hw.board = true;
  rig.ready();
  rig.send("GRIP 0");
  rig.run(0.6f);
  const float at = rig.hw.us[6];
  CHECK(at > 1300 && at < 1700);
  rig.hw.power.amps[6] = (robot::GRIPPER_TOUCH_CURRENT + robot::GRIPPER_CURRENT_LIMIT) / 2;
  rig.run(1);
  CHECK(fabsf(rig.hw.us[6] - at) < 15);  // предмет зажат, губки дальше не идут
  CHECK(has(rig.hw.out.back(), "grip holds"));
  CHECK(rig.arm.state() == State::IDLE);
  rig.send("GRIP 25");  // открывать ток не мешает
  rig.run(3);
  CHECK(fabsf(rig.hw.us[6] - 1800) < 0.1f);
}

static Rig& withFingers(Rig& rig) {
  rig.hw.fingers = true;
  rig.ready();
  rig.send("GRIP 25");
  rig.run(3);
  return rig;
}

static void testFingerGrip() {
  Rig hard;
  withFingers(hard);
  hard.hw.object = 20;
  hard.send("GRIP 0");
  hard.run(4);
  CHECK(hard.hw.said("TOUCH left at") && hard.hw.said("TOUCH right at"));
  CHECK(has(hard.hw.out.back(), "DONE grip holds") && has(hard.hw.out.back(), "gave 0."));
  CHECK(hard.arm.gripMode() == GripMode::HOLD);
  CHECK(fabsf(Fake::force(hard.hw.press(0)) - robot::GRIP_FORCE) < 0.3f);
  const float at = hard.hw.gap();
  EXPECT(hard, "GRIP 0 2.5", "OK");  // пальцы уже держат: ноль не снимается, сила растёт
  hard.run(2);
  CHECK(hard.hw.gap() < at && fabsf(Fake::force(hard.hw.press(1)) - 2.5f) < 0.3f);
  EXPECT(hard, "TOUCH", "holding");
  EXPECT(hard, "GRIP 25", "OK");
  hard.run(3);
  CHECK(hard.arm.gripMode() == GripMode::WIDTH && fabsf(hard.hw.gap() - 25) < 0.1f);

  Rig soft;  // губка: 0,5 Н/мм
  withFingers(soft);
  soft.hw.object = 20;
  soft.hw.stiff = 0.5f;
  soft.send("GRIP 0 1");
  soft.run(8);
  const size_t gave = soft.hw.out.back().find("gave ");
  CHECK(gave != std::string::npos && atof(soft.hw.out.back().c_str() + gave + 5) > 2);

  Rig empty;
  withFingers(empty);
  empty.send("GRIP 0");
  empty.run(5);
  CHECK(has(empty.hw.out.back(), "nothing between"));
  empty.send("GRIP 25");
  empty.run(3);
  EXPECT(empty, "GRIP 0 9", "ERR usage");
}

static void testFingerOffCentre() {
  Rig rig;
  withFingers(rig);
  rig.hw.object = 10;
  rig.hw.off = 4;
  rig.send("GRIP 0");
  rig.run(5);
  CHECK(rig.hw.said("only the left finger"));
  CHECK(Fake::force(rig.hw.press(0)) < robot::GRIP_FORCE_MAX + 0.5f && rig.arm.state() == State::IDLE);
}

static void testFingerSlip() {
  Rig rig;
  withFingers(rig);
  rig.hw.object = 20;
  rig.send("GRIP 0");
  rig.run(4);
  rig.hw.side = 0.9f;  // тяжёлый предмет тянет вниз
  rig.run(2);
  CHECK(rig.hw.said("grip raised"));
  CHECK(Fake::force(rig.hw.press(0)) > 0.9f / robot::MU_PAD * 1.3f);
  rig.hw.side = 2.5f;
  rig.run(3);
  CHECK(rig.hw.said("slips"));
  CHECK(Fake::force(rig.hw.press(0)) < robot::GRIP_FORCE_MAX + 0.4f);

  rig.send("Q 40 30 -30 0 0 0");
  rig.run(0.2f);
  rig.hw.object = 0;
  rig.run(0.3f);
  CHECK(rig.hw.said("lost the object"));
  CHECK(rig.arm.state() == State::STOPPED && rig.hw.active() == CHANNELS);
}

// Серво слабее расчётного: силу снижаем, пока ток не станет допустимым, руку не останавливаем.
static void testFingerCurrent() {
  Rig rig;
  rig.hw.board = true;
  withFingers(rig);
  rig.hw.object = 20;
  rig.send("GRIP 0 3");
  for (int i = 0; i < 400; i++) {
    rig.hw.power.amps[6] = 0.1f * Fake::force(rig.hw.press(0));
    rig.run(0.02f);
  }
  CHECK(rig.hw.said("lowering the grip") && rig.hw.said("DONE grip holds"));
  CHECK(rig.hw.power.amps[6] < robot::GRIPPER_TOUCH_CURRENT * 1.02f && rig.hw.power.amps[6] > robot::GRIPPER_TOUCH_CURRENT * 0.7f);
  CHECK(rig.arm.state() == State::IDLE && rig.arm.gripMode() == GripMode::HOLD);
}

static void testFingerLoss() {
  Rig rig;
  withFingers(rig);
  rig.hw.object = 20;
  rig.send("GRIP 0");
  rig.run(4);
  const float at = rig.hw.us[6];
  rig.hw.fingers = false;  // кабель оборван: предмет не выпускать
  rig.run(1);
  CHECK(rig.hw.said("fingers do not answer") && rig.hw.us[6] == at);
  CHECK(rig.arm.state() == State::IDLE && rig.arm.gripMode() == GripMode::WIDTH);
  EXPECT(rig, "GRIP 0 2", "ERR");
  EXPECT(rig, "TOUCH", "ERR");
  EXPECT(rig, "GRIP 25", "OK");
}

static void testFingerZero() {
  Rig rig;
  withFingers(rig);
  EXPECT(rig, "TOUCH CAL 1 200", "ERR");  // нуля ещё нет
  rig.send("TOUCH ZERO");
  rig.run(0.5f);
  CHECK(rig.hw.said("DONE touch zero") && rig.hw.hasTouch && fabsf(rig.hw.touchCal.rest[1] - rig.hw.rest) < 0.1f);

  rig.hw.object = 25.5f;  // груз на накладках: прошивка видит расчётную силу, на деле она вдвое больше
  rig.run(0.1f);
  const float seen = Fake::force(rig.hw.press(0));
  char line[40];
  snprintf(line, sizeof(line), "TOUCH CAL 1 %.0f", 2 * seen / 9.81f * 1000);
  EXPECT(rig, line, "OK left finger gain");
  CHECK(fabsf(rig.hw.touchCal.gain[0] - 2) < 0.02f);
  rig.hw.object = 25.1f;
  rig.run(0.1f);
  EXPECT(rig, "TOUCH CAL 2 400", "ERR");  // груз лежит не на этом пальце
  CHECK(rig.hw.touchCal.gain[1] == 1);

  Rig again;  // перезагрузка с предметом в губках: зажатую накладку нельзя принять за ноль
  again.hw.touchCal = rig.hw.touchCal;
  again.hw.hasTouch = true;
  again.hw.object = 26;
  withFingers(again);
  again.send("GRIP 0");
  again.run(1);
  CHECK(again.hw.said("already pressed") && again.arm.gripMode() == GripMode::WIDTH && fabsf(again.hw.gap() - 25) < 0.1f);

  Rig bare;
  withFingers(bare);
  bare.hw.rest = -18;  // магнит вклеен другой стороной
  bare.send("GRIP 0");
  bare.run(1);
  CHECK(bare.hw.said("no magnet"));
}

static void testFingerGuard() {
  for (int on = 1; on >= 0; on--) {
    Rig rig;
    withFingers(rig);
    rig.send("TOUCH ZERO");
    rig.run(0.5f);
    if (!on) EXPECT(rig, "TOUCH GUARD 0", "OK");
    rig.send("Q 40 30 -30 0 0 0");
    rig.run(0.2f);
    rig.hw.object = 26;  // рука наехала накладкой на что-то
    rig.run(0.1f);
    CHECK(rig.arm.state() == (on ? State::STOPPED : State::MOVING));
    CHECK(rig.hw.said("hit something") == bool(on));
  }
}

static void testBoardLoss() {
  Rig rig;
  rig.hw.board = true;
  rig.ready();
  rig.send("Q 40 30 -30 0 0 0");
  rig.run(0.2f);
  rig.hw.board = false;
  rig.arm.tick(DT);
  CHECK(rig.arm.state() == State::STOPPED);
  CHECK(rig.hw.active() == CHANNELS);
}

static void testWithoutBoard() {
  Rig rig;
  rig.hw.power.amps[1] = 50;
  rig.hw.power.stopPressed = true;
  rig.ready();
  rig.run(5);
  CHECK(rig.arm.state() == State::IDLE);
}

int main() {
  testRoundTrip();
  testTable();
  testRail();
  testEmergencyStop();
  testOverload();
  testTouch();
  testFingerGrip();
  testFingerOffCentre();
  testFingerSlip();
  testFingerCurrent();
  testFingerLoss();
  testFingerZero();
  testFingerGuard();
  testBoardLoss();
  testWithoutBoard();
  if (failures) printf("ошибок: %d\n", failures);
  return failures ? 1 : 0;
}
