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
  testBoardLoss();
  testWithoutBoard();
  if (failures) printf("ошибок: %d\n", failures);
  return failures ? 1 : 0;
}
