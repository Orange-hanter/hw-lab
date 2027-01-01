#include "arm.hpp"

#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "robot_model.hpp"
#include "safety.hpp"

namespace {
constexpr float DEG = 3.14159265f / 180;
constexpr float SLOW = 0.2f;            // скорость после включения и после STOP
constexpr float ENABLE_PAUSE = 0.3f;    // с между включением каналов, чтобы не просадить питание
constexpr float UNCONFIRMED_STEP = 10;  // град за команду J, пока калибровка не сохранена
constexpr float PULSE_STEP = 50;        // мкс за команду PULSE
constexpr float GRIP_WIDTH_MM = robot::GRIP_WIDTH * 1000;
constexpr float RAIL_LOW = 4.8f;        // В, ниже этого серво теряют момент
constexpr float RAIL_DELAY = 0.3f;      // с на заряд ёмкости шины серво до первого канала
constexpr float GRIP_RATE = 600;        // мкс/с
constexpr float GRIP_RATE_TOUCH = 300;  // мкс/с, когда касание ловится по току
constexpr float GRIP_BACK = 12;         // мкс назад после касания: пока ток измерен, импульс успел уйти дальше
constexpr int TOUCH_TICKS = 2;          // циклов подряд
constexpr int MAX_WRITE_ERRORS = 3;
constexpr const char* FINGER[FINGERS] = {"left", "right"};
constexpr int ZERO_TICKS = 10;          // отсчётов в нуле пальцев
constexpr int FINGER_MISSES = 5;        // циклов без ответа, пока верим последнему отсчёту
constexpr float PRESSED = 0.3f;         // Н: палец уже чего-то касается, ноль снимать нельзя
constexpr float GUARD_FORCE = 0.5f;     // Н сверх того, что было в начале движения: рука на что-то наехала
constexpr float GRIP_FORCE_MIN = 0.3f;  // Н на палец
constexpr float FORCE_RATE = 100;       // мкс/с на ньютон ошибки: контур около 1,3 Гц, медленнее серво
constexpr float FORCE_BAND = 0.3f;      // Н: меньшую ошибку не поправляем, серво зря не дёргается
constexpr float FORCE_NEAR = 0.05f;     // Н: начали поправлять — доводим до этой
constexpr int STEADY_TICKS = 5;
constexpr int HOT_TICKS = 25;           // пока губки сжимаются, ток выше, чем потом
constexpr float SLIP_MARGIN = 1.5f;     // запас по трению
constexpr float SHEAR_MIN = 0.25f;      // Н: меньше — шум и поле Земли
constexpr float EMPTY_WIDTH = 0.0008f;  // м: накладки упёрлись друг в друга

const char* stateName(State s) {
  switch (s) {
    case State::NO_DRIVER: return "NO_DRIVER";
    case State::FAULT: return "FAULT";
    case State::DISABLED: return "DISABLED";
    case State::ENABLING: return "ENABLING";
    case State::IDLE: return "IDLE";
    case State::MOVING: return "MOVING";
    case State::STOPPED: return "STOPPED";
  }
  return "?";
}
float clamp(float v, float lo, float hi) { return fmaxf(lo, fminf(hi, v)); }
}  // namespace

// Слова команды в верхнем регистре; number() принимает только конечное число без хвоста.
struct Arm::Args {
  static constexpr int MAX = 8;
  char buffer[96];
  const char* word[MAX];
  int count = 0;
  bool overflow = false;

  explicit Args(const char* line) {
    size_t n = 0;
    for (; line[n] && n < sizeof(buffer) - 1; n++) buffer[n] = char(toupper(static_cast<unsigned char>(line[n])));
    overflow = line[n] != 0;
    buffer[n] = 0;
    char* rest = buffer;
    for (char* w = strtok_r(rest, " \t\r\n", &rest); w; w = strtok_r(nullptr, " \t\r\n", &rest)) {
      if (count == MAX) { overflow = true; break; }
      word[count++] = w;
    }
  }
  bool is(int i, const char* text) const { return i < count && strcmp(word[i], text) == 0; }
  bool number(int i, float& value) const {
    if (i >= count) return false;
    char* end;
    value = strtof(word[i], &end);
    return end != word[i] && *end == 0 && std::isfinite(value);
  }
  bool numbers(int first, float* values, int n) const {
    if (count != first + n) return false;
    for (int i = 0; i < n; i++)
      if (!number(first + i, values[i])) return false;
    return true;
  }
  // Номер 1..max в индекс 0..max−1.
  bool index(int i, int max, int& value) const {
    float v;
    if (!number(i, v) || v != floorf(v) || v < 1 || v > max) return false;
    value = int(v) - 1;
    return true;
  }
};

void Arm::say(const char* format, ...) {
  char line[200];
  va_list args;
  va_start(args, format);
  vsnprintf(line, sizeof(line), format, args);
  va_end(args);
  hw_.print(line);
}

// ---------------------------------------------------------------- включение и остановка

void Arm::begin() {
  Calibration stored;
  if (hw_.loadCalibration(stored)) {
    if (int bad = findCalibrationError(stored)) say("ERR stored calibration rejected (item %d), using defaults", bad);
    else cal_ = stored;
  }
  gripPulse_ = gripTarget_ = cal_.gripOpen;
  SavedPose pose;
  if (hw_.loadPose(pose)) {
    bool ok = pose.gripPulse >= PULSE_MIN && pose.gripPulse <= PULSE_MAX;
    for (float a : pose.q) ok = ok && fabsf(a) <= 3.2f;
    if (ok) {
      memcpy(q_, pose.q, sizeof(q_));
      gripPulse_ = gripTarget_ = pose.gripPulse;
      poseKnown_ = true;
    }
  }
  TouchCalib fingers;
  if (hw_.loadTouch(fingers)) {
    if (touchCalibOk(fingers)) touch_.calib = fingers;
    else say("ERR stored finger calibration rejected, using defaults");
  }
  connectDriver();
}

// Состояние определяется по самому PCA9685, а не по причине сброса ESP32: перезагрузка кнопкой
// или монитором порта выглядит как включение питания, но серво в это время держат руку.
void Arm::connectDriver() {
  memset(on_, 0, sizeof(on_));
  enabled_ = 0;
  dirty_ = false;
  writeErrors_ = 0;
  const DriverStatus status = hw_.driverStatus();
  if (status != DriverStatus::OUTPUTS_ACTIVE) hw_.setRail(false);
  switch (status) {
    case DriverStatus::ABSENT:
      state_ = State::NO_DRIVER;
      say("ERR PCA9685 does not answer: check power, SDA, SCL, then send RESUME");
      return;
    case DriverStatus::OUTPUTS_ACTIVE:
      state_ = State::FAULT;
      say("FAULT servos still hold the arm: support it, then send RESUME (torque will be released)");
      return;
    case DriverStatus::OUTPUTS_OFF:
      if (hw_.resetDriver()) {
        state_ = State::DISABLED;
        say("READY outputs are off, send ENABLE");
      } else {
        state_ = State::NO_DRIVER;
        say("ERR PCA9685 setup failed, send RESUME to retry");
      }
  }
}

void Arm::enable(const Args& args) {
  if (state_ != State::DISABLED) return say("ERR ENABLE works only in DISABLED");
  measured_ = hw_.readPower(power_);
  if (measured_ && power_.stopPressed) return say("ERR emergency stop is pressed");
  if (args.is(1, "ZERO") && args.count == 2) {
    memset(q_, 0, sizeof(q_));
  } else if (!(args.is(1, "LAST") && args.count == 2 && poseKnown_)) {
    // Обратной связи нет: при включении серво на полной скорости прыгнет в заданный угол.
    if (poseKnown_)
      say("POSE last %.1f %.1f %.1f %.1f %.1f %.1f", q_[0] / DEG, q_[1] / DEG, q_[2] / DEG, q_[3] / DEG, q_[4] / DEG, q_[5] / DEG);
    return say("ERR set the arm by hand, then send %sENABLE ZERO (stretched forward)", poseKnown_ ? "ENABLE LAST (pose above) or " : "");
  }
  poseKnown_ = true;
  speed_ = SLOW;
  enabled_ = 0;
  enableTimer_ = measured_ ? ENABLE_PAUSE - RAIL_DELAY : ENABLE_PAUSE;
  memset(overload_, 0, sizeof(overload_));
  gripMode_ = GripMode::WIDTH;
  hw_.setRail(true);
  state_ = State::ENABLING;
  say("OK enabling");
}

void Arm::disable() {
  if (state_ == State::FAULT || state_ == State::NO_DRIVER) return resume();
  if (!outputsOn()) return say("OK outputs are already off");
  storePose();
  // Даже если шина не ответила, прошивка больше не считает позу удерживаемой.
  const bool ok = hw_.resetDriver();
  hw_.setRail(false);
  memset(on_, 0, sizeof(on_));
  dirty_ = false;
  state_ = ok ? State::DISABLED : State::NO_DRIVER;
  say(ok ? "OK outputs are off" : "ERR PCA9685 does not answer: cut servo power");
}

void Arm::stop() {
  if (!outputsOn()) return say(state_ == State::DISABLED ? "OK outputs are already off" : "OK nothing is moving, see STATUS");
  if (gripMode_ != GripMode::HOLD) freezeGrip();
  speed_ = SLOW;
  state_ = State::STOPPED;
  storePose();
  say("OK stopped, holding; RESUME to continue");
}

void Arm::resume() {
  switch (state_) {
    case State::NO_DRIVER:
      return connectDriver();
    case State::FAULT:
      if (hw_.resetDriver()) {
        hw_.setRail(false);
        state_ = State::DISABLED;
        return say("OK outputs are off, send ENABLE");
      }
      state_ = State::NO_DRIVER;
      return say("ERR PCA9685 does not answer: cut servo power");
    case State::STOPPED:
      state_ = enabled_ < CHANNELS ? State::ENABLING : State::IDLE;
      return say("OK resumed, speed %.2f", speed_);
    default:
      return say("ERR nothing to resume");
  }
}

// ---------------------------------------------------------------- движение

bool Arm::readyToMove() {
  if (state_ == State::IDLE) return true;
  say("ERR cannot move in %s", stateName(state_));
  return false;
}

void Arm::start(PlanResult plan, const Move& move) {
  switch (plan.error) {
    case PlanError::NONE:
      move_ = move;
      for (int i = 0; i < FINGERS; i++) guardBase_[i] = touch_[i].normal;
      state_ = State::MOVING;
      return say("OK moving %.1f s", move.duration);
    case PlanError::JOINT_LIMIT:
      return say("ERR joint %d limit at %.0f%% of the path", plan.joint + 1, plan.at * 100);
    case PlanError::KEEP_OUT:
      return say("ERR path hits the table or the base at %.0f%%", plan.at * 100);
    case PlanError::JUMP:
      return say("ERR joint %d jumps at %.0f%%: singularity, use IK or another waypoint", plan.joint + 1, plan.at * 100);
    case PlanError::UNREACHABLE:
      return say("ERR path leaves the workspace at %.0f%%", plan.at * 100);
  }
}

void Arm::moveJoints(const float to[6]) {
  Move move;
  start(planJoints(cal_, q_, to, speed_, move), move);
}

void Arm::moveTool(const Args& args, bool line) {
  float v[6];
  if (!args.numbers(1, v, 6)) return say("ERR usage: %s x y z phi yaw roll (mm, deg)", args.word[0]);
  if (!readyToMove()) return;
  if (!cal_.confirmed) return say("ERR calibration is not saved, see CAL");
  const ToolTarget target = {{v[0] / 1000, v[1] / 1000, v[2] / 1000}, v[3] * DEG, v[4] * DEG, v[5] * DEG};
  float q[6];
  if (!solveIK(target, elbowUp_, q_, q))
    return say("ERR unreachable: wrist distance %.1f mm, allowed %.0f..%.0f", wristDistance(target) * 1000,
               fabsf(robot::L2 - robot::L3) * 1000, (robot::L2 + robot::L3) * 1000);
  if (line) {
    Move move;
    return start(planLine(cal_, q_, target, speed_, move), move);
  }
  if (int j = findLimitViolation(cal_, q); j >= 0)
    return say("ERR joint %d limit: needs %.1f deg, allowed %.0f..%.0f; try ELBOW %d", j + 1, q[j] / DEG,
               cal_.joints[j].min / DEG, cal_.joints[j].max / DEG, elbowUp_ ? 0 : 1);
  moveJoints(q);
}

void Arm::grip(const Args& args) {
  float width, force = robot::GRIP_FORCE;
  const bool withForce = args.count == 3;
  if (args.count < 2 || args.count > 3 || !args.number(1, width) || width < 0 || width > GRIP_WIDTH_MM ||
      (withForce && (!args.number(2, force) || force < GRIP_FORCE_MIN || force > robot::GRIP_FORCE_MAX)))
    return say("ERR usage: GRIP 0..%.0f (mm) [%.1f..%.1f (N)]", GRIP_WIDTH_MM, GRIP_FORCE_MIN, robot::GRIP_FORCE_MAX);
  if (state_ != State::MOVING && !readyToMove()) return;
  if (!cal_.confirmed) return say("ERR calibration is not saved, see CAL");
  if (withForce && !fingers_) return say("ERR fingers do not answer: GRIP takes only the width");
  gripTarget_ = cal_.gripClosed + (cal_.gripOpen - cal_.gripClosed) * width / GRIP_WIDTH_MM;
  zeroing_ = false;
  if (!fingers_ || width / 1000 >= gripWidth()) {
    gripMode_ = GripMode::WIDTH;
    return say("OK grip %.1f mm", width);
  }
  wantForce_ = force;
  for (bool& s : seen_) s = false;
  if (touch_.zeroed() && fmaxf(touch_[0].normal, touch_[1].normal) > PRESSED) {
    gripMode_ = GripMode::CLOSE;
  } else {  // пальцы пустые: новый ноль заодно убирает дрейф датчиков
    gripMode_ = GripMode::ZERO;
    zeroing_ = true;
    saveZero_ = false;
    touch_.dropZero();
  }
  say("OK grip %.1f mm, %.1f N", width, force);
}

// ---------------------------------------------------------------- калибровка

// Угол пересчитывается из импульса, поэтому поза в прошивке остаётся согласованной с серво.
void Arm::pulse(const Args& args) {
  int i;
  float us;
  if (args.count != 3 || !args.index(1, CHANNELS, i) || !args.number(2, us) || us < PULSE_MIN || us > PULSE_MAX)
    return say("ERR usage: PULSE 1..7 500..2500 (7 is the gripper)");
  if (!readyToMove()) return;
  const float now = i < 6 ? angleToPulse(cal_.joints[i], q_[i]) : gripPulse_;
  if (fabsf(us - now) > PULSE_STEP) return say("ERR step is limited to %.0f us, now %.0f", PULSE_STEP, now);
  if (i < 6) {
    q_[i] = pulseToAngle(cal_.joints[i], us);
  } else {
    gripPulse_ = us;
    freezeGrip();
  }
  dirty_ = true;
  storePose();
  say("OK pulse %d = %.0f us", i + 1, us);
}

void Arm::calibrate(const Args& args) {
  if (args.count == 1) return printCalibration();
  if (state_ != State::IDLE && state_ != State::DISABLED) return say("ERR CAL works only in IDLE or DISABLED");
  if (args.is(1, "SAVE") && args.count == 2) {
    if (int bad = findCalibrationError(cal_)) return say("ERR item %d: pulses at the limits must stay in 500..2500", bad);
    cal_.confirmed = true;
    if (!hw_.saveCalibration(cal_)) {
      cal_.confirmed = false;
      return say("ERR flash write failed");
    }
    return say("OK calibration saved");
  }

  Calibration next = cal_;
  next.confirmed = false;
  int i = 0;
  float a, b;
  if (args.is(1, "RESET") && args.count == 2) {
    next = defaultCalibration();
  } else if (args.is(1, "GRIP") && args.count == 4 && args.number(2, a) && args.number(3, b)) {
    next.gripClosed = a;
    next.gripOpen = b;
  } else if (args.is(1, "ZERO") && args.count == 3 && args.index(2, 6, i)) {
    if (state_ != State::IDLE) return say("ERR ENABLE first or give the pulse: CAL ZERO joint us");
    next.joints[i].pulseZero = angleToPulse(cal_.joints[i], q_[i]);
  } else if (args.is(1, "ZERO") && args.count == 4 && args.index(2, 6, i) && args.number(3, a)) {
    next.joints[i].pulseZero = a;
  } else if (args.is(1, "SIGN") && args.count == 4 && args.index(2, 6, i) && args.number(3, a) && fabsf(a) == 1) {
    next.joints[i].sign = a;
  } else if (args.is(1, "SCALE") && args.count == 4 && args.index(2, 6, i) && args.number(3, a) && a >= 200 && a <= 1500) {
    next.joints[i].usPerRad = a;
  } else if (args.is(1, "LIMIT") && args.count == 5 && args.index(2, 6, i) && args.number(3, a) && args.number(4, b) &&
             a < b && a * DEG >= robot::JOINTS[i].min - 1e-3f && b * DEG <= robot::JOINTS[i].max + 1e-3f) {
    next.joints[i].min = a * DEG;
    next.joints[i].max = b * DEG;
  } else {
    return say("ERR usage: CAL [ZERO j [us] | SIGN j 1/-1 | SCALE j us_per_rad | LIMIT j min max | GRIP closed open | SAVE | RESET]");
  }
  if (state_ == State::IDLE) {  // импульс на серво не меняется, меняется его трактовка
    for (int k = 0; k < 6; k++) q_[k] = pulseToAngle(next.joints[k], angleToPulse(cal_.joints[k], q_[k]));
  }
  cal_ = next;
  say("OK, not saved yet: CAL SAVE");
}

// ---------------------------------------------------------------- печать

void Arm::printCalibration() {
  for (int i = 0; i < 6; i++) {
    const JointCalib& j = cal_.joints[i];
    say("CAL %d ch=%d zero=%.0f sign=%+.0f scale=%.1f limit=%.0f..%.0f", i + 1, robot::JOINTS[i].channel, j.pulseZero, j.sign,
        j.usPerRad, j.min / DEG, j.max / DEG);
  }
  say("CAL grip ch=%d closed=%.0f open=%.0f", robot::GRIPPER_CHANNEL, cal_.gripClosed, cal_.gripOpen);
  say(cal_.confirmed ? "OK saved" : "OK not saved");
}

void Arm::printTool() {
  if (!poseKnown_) return say("ERR pose is unknown until ENABLE");
  const ToolTarget t = toolFromPose(forwardKinematics(q_));
  say("TCP x=%.1f y=%.1f z=%.1f phi=%.1f yaw=%.1f roll=%.1f", t.p.x * 1000, t.p.y * 1000, t.p.z * 1000, t.phi / DEG,
      t.yaw / DEG, t.roll / DEG);
}

void Arm::printStatus() {
  say("STATE %s cal=%d speed=%.2f elbow=%s", stateName(state_), cal_.confirmed, speed_, elbowUp_ ? "up" : "down");
  if (!poseKnown_) return;
  say("Q %.1f %.1f %.1f %.1f %.1f %.1f", q_[0] / DEG, q_[1] / DEG, q_[2] / DEG, q_[3] / DEG, q_[4] / DEG, q_[5] / DEG);
  printTool();
  if (measured_) {
    const float* a = power_.amps;
    say("POWER %.2f V, A: %.2f %.2f %.2f %.2f %.2f %.2f grip %.2f", power_.volts, a[0], a[1], a[2], a[3], a[4], a[5], a[6]);
  }
  if (fingers_) printTouch();
}

void Arm::printTouch() {
  if (!fingers_) return say("ERR fingers do not answer");
  if (!touch_.zeroed()) return say("TOUCH no zero yet: open the grip and send TOUCH ZERO");
  say("TOUCH left %.2f N side %.2f, right %.2f N side %.2f, %.1f mm%s", touch_[0].normal, touch_[0].shear, touch_[1].normal, touch_[1].shear,
      gripWidth() * 1000, gripMode_ == GripMode::HOLD ? ", holding" : "");
}

void Arm::printGravity(const Args& args) {
  float grams = robot::PAYLOAD_MAX * 1000;
  if (args.count > 1 && (!args.numbers(1, &grams, 1) || grams < 0)) return say("ERR usage: GRAVITY [grams]");
  if (!poseKnown_) return say("ERR pose is unknown until ENABLE");
  float g[6];
  gravityTorques(q_, grams / 1000, g);
  for (int i = 1; i < 5; i++) say("G%d %+.3f Nm %.0f%%", i + 1, g[i], fabsf(g[i]) / robot::JOINTS[i].stallTorque * 100);
}

// ---------------------------------------------------------------- пальцы

float Arm::gripWidth() const { return (gripPulse_ - cal_.gripClosed) / (cal_.gripOpen - cal_.gripClosed) * robot::GRIP_WIDTH; }

void Arm::freezeGrip() {
  gripTarget_ = gripPulse_;
  gripMode_ = GripMode::WIDTH;
  zeroing_ = false;
}

void Arm::touchCommand(const Args& args) {
  if (args.count == 1) return printTouch();
  int i;
  float v;
  if (args.is(1, "GUARD") && args.count == 3 && args.number(2, v) && (v == 0 || v == 1)) {
    guard_ = v == 1;
    return say("OK guard %s", guard_ ? "on" : "off");
  }
  if (!fingers_) return say("ERR fingers do not answer");
  if (args.is(1, "ZERO") && args.count == 2) {
    if (gripMode_ != GripMode::WIDTH) return say("ERR the grip is busy: open it first");
    zeroing_ = saveZero_ = true;
    touch_.dropZero();
    return say("OK do not touch the fingers");
  }
  // Груз известной массы лежит на накладке. Одного числа хватает: форма кривой от пластика не зависит.
  if (args.is(1, "CAL") && args.count == 4 && args.index(2, FINGERS, i) && args.number(3, v) && v >= 20 && v <= 400) {
    if (!touch_.zeroed()) return say("ERR TOUCH ZERO first");
    TouchCalib next = touch_.calib;
    next.gain[i] *= v / 1000 * 9.81f / touch_[i].normal;
    if (touch_[i].normal <= 0 || !touchCalibOk(next)) return say("ERR %s finger reads %.2f N: wrong finger or no weight", FINGER[i], touch_[i].normal);
    if (!hw_.saveTouch(next)) return say("ERR flash write failed");
    touch_.calib = next;
    return say("OK %s finger gain %.3f", FINGER[i], next.gain[i]);
  }
  say("ERR usage: TOUCH [ZERO | CAL 1/2 20..400 (g) | GUARD 0/1]");
}

void Arm::finishZero() {
  zeroing_ = false;
  int i;
  const ZeroResult result = touch_.finishZero(i, !saveZero_);
  if (result == ZeroResult::OK) {
    if (gripMode_ == GripMode::ZERO) gripMode_ = GripMode::CLOSE;
    if (!saveZero_) return;
    for (int k = 0; k < FINGERS; k++) touch_.calib.rest[k] = touch_.rest(k);
    if (!hw_.saveTouch(touch_.calib)) return say("ERR flash write failed");
    return say("DONE touch zero, magnets %.1f and %.1f mT", touch_.rest(0), touch_.rest(1));
  }
  if (gripMode_ == GripMode::ZERO) freezeGrip();
  say("ERR %s finger: %s, zero not taken", FINGER[i],
      result == ZeroResult::NO_MAGNET ? "no magnet or its wrong side" : result == ZeroResult::SHAKING ? "something moves it" : "already pressed");
}

void Arm::watchFingers() {
  FingerField field[FINGERS];
  if (!hw_.readTouch(field)) {
    if (fingers_ && ++fingerMisses_ >= FINGER_MISSES) {
      fingers_ = false;
      if (gripMode_ != GripMode::WIDTH) freezeGrip();  // предмет остаётся зажат последним импульсом
      say("ERR fingers do not answer: grip by current only");
    }
    return;
  }
  fingerMisses_ = 0;
  if (!fingers_) say("TOUCH fingers answer");
  fingers_ = true;
  if (zeroing_) {
    touch_.addZero(field, gripWidth());
    if (touch_.samples() >= ZERO_TICKS) finishZero();
  }
  touch_.update(field, gripWidth());
  if (!guard_ || state_ != State::MOVING || gripMode_ != GripMode::WIDTH || gripPulse_ != gripTarget_) return;
  for (int i = 0; i < FINGERS; i++) {
    if (touch_[i].normal < guardBase_[i] + GUARD_FORCE) continue;
    say("TOUCH %s finger hit something: %.1f N", FINGER[i], touch_[i].normal);
    return stop();
  }
}

// Губки сходятся, пока предмета не коснутся обе накладки. Они связаны шестернёй, поэтому
// предмет не по центру сначала трогает одну и сдвигается ею к другой.
void Arm::closeGrip(float dt) {
  for (int i = 0; i < FINGERS; i++) {
    if (seen_[i] || touch_[i].normal < robot::TOUCH_ON) continue;
    seen_[i] = true;
    say("TOUCH %s at %.1f mm", FINGER[i], gripWidth() * 1000);
  }
  const float least = fminf(touch_[0].normal, touch_[1].normal), most = fmaxf(touch_[0].normal, touch_[1].normal);
  if (least > robot::TOUCH_ON) {
    if (gripWidth() < EMPTY_WIDTH) {
      freezeGrip();
      return say("DONE grip closed: nothing between the fingers");
    }
    gripMode_ = GripMode::HOLD;
    gripTarget_ = gripPulse_;
    firstWidth_ = gripWidth();
    firstTravel_ = touch_.travel(0) + touch_.travel(1);
    held_ = slipSaid_ = false;
    adjusting_ = true;
    steady_ = lost_ = hot_ = 0;
    forceCap_ = robot::GRIP_FORCE_MAX;
    return;
  }
  if (most > robot::GRIP_FORCE_MAX || most > fmaxf(1.5f * wantForce_, 1)) {
    freezeGrip();
    return say("ERR only the %s finger touches: the object is off centre and does not move", FINGER[touch_[0].normal > touch_[1].normal ? 0 : 1]);
  }
  const bool any = most > robot::TOUCH_ON;
  if (gripPulse_ == gripTarget_) {
    gripMode_ = GripMode::WIDTH;
    return say("DONE grip %.1f mm: %s", gripWidth() * 1000, any ? "only one finger touches" : "nothing between the fingers");
  }
  const float step = GRIP_RATE_TOUCH * (any ? 0.3f : 1) * dt;
  gripPulse_ += clamp(gripTarget_ - gripPulse_, -step, step);
  dirty_ = true;
}

void Arm::holdGrip(float dt) {
  const float force = touch_.mean(), side = fmaxf(touch_[0].shear, touch_[1].shear);
  lost_ = fmaxf(touch_[0].normal, touch_[1].normal) < robot::TOUCH_ON ? lost_ + 1 : 0;
  if (lost_ >= STEADY_TICKS) {
    freezeGrip();
    say("ERR the grip lost the object");
    if (state_ == State::MOVING) stop();
    return;
  }
  // Серво слабее расчётного или губки трутся: сила есть, но ток такой, что долго держать нельзя.
  hot_ = measured_ && power_.amps[6] > robot::GRIPPER_TOUCH_CURRENT ? hot_ + 1 : 0;
  if (hot_ >= HOT_TICKS) {
    hot_ = 0;
    if (forceCap_ == robot::GRIP_FORCE_MAX) say("TOUCH the gripper servo is overloaded: lowering the grip from %.1f N", force);
    const float less = fminf(sqrtf(robot::GRIPPER_TOUCH_CURRENT / power_.amps[6]), 0.95f);  // ток растёт как квадрат силы
    forceCap_ = fmaxf(less * fminf(forceCap_, force), GRIP_FORCE_MIN);
    wantForce_ = fminf(wantForce_, forceCap_);
    adjusting_ = true;
  }
  // Сдвиг растёт с весом и ускорением: прижим держим в SLIP_MARGIN раз больше того, при котором предмет поедет.
  const float need = fminf(side * SLIP_MARGIN / robot::MU_PAD, forceCap_);
  if (side > SHEAR_MIN && need > wantForce_ + FORCE_BAND / 2) {
    wantForce_ = need;
    say("TOUCH side load %.1f N: grip raised to %.1f N", side, wantForce_);
  }
  if (!slipSaid_ && side > robot::MU_PAD * force && force > forceCap_ - FORCE_BAND) {
    slipSaid_ = true;
    say("ERR the object slips: side load %.1f N", side);
  }
  const float error = wantForce_ - force;
  adjusting_ = fabsf(error) > (adjusting_ ? FORCE_NEAR : FORCE_BAND);
  if (adjusting_) {
    const float closing = cal_.gripClosed < cal_.gripOpen ? -1 : 1;
    const float step = clamp(FORCE_RATE * error, -GRIP_RATE_TOUCH, GRIP_RATE_TOUCH) * dt;
    gripPulse_ = clamp(gripPulse_ + closing * step, fminf(cal_.gripClosed, cal_.gripOpen), fmaxf(cal_.gripClosed, cal_.gripOpen));
    gripTarget_ = gripPulse_;
    dirty_ = true;
  }
  steady_ = adjusting_ ? 0 : steady_ + 1;
  if (!held_ && steady_ >= STEADY_TICKS) {
    held_ = true;
    // Губки сошлись больше, чем вдавились накладки: остальное отдал предмет.
    const float gave = firstWidth_ - gripWidth() - (touch_.travel(0) + touch_.travel(1) - firstTravel_);
    say("DONE grip holds at %.1f mm with %.1f N, the object gave %.1f mm", gripWidth() * 1000, force, fmaxf(gave, 0) * 1000);
  }
}

void Arm::moveGrip(float dt) {
  switch (gripMode_) {
    case GripMode::ZERO: return;
    case GripMode::CLOSE: return closeGrip(dt);
    case GripMode::HOLD: return holdGrip(dt);
    case GripMode::WIDTH: break;
  }
  if (gripPulse_ == gripTarget_) return;
  const float step = (measured_ ? GRIP_RATE_TOUCH : GRIP_RATE) * dt;
  gripPulse_ += clamp(gripTarget_ - gripPulse_, -step, step);
  dirty_ = true;
}

// ---------------------------------------------------------------- разбор команд

void Arm::handle(const char* line) {
  const Args args(line);
  if (args.overflow) return say("ERR line is too long");
  if (args.count == 0) return;

  if (args.is(0, "STOP")) return stop();
  if (args.is(0, "DISABLE")) return disable();
  if (args.is(0, "PING")) return say("PONG");
  if (args.is(0, "STATUS")) return printStatus();
  if (args.is(0, "RESUME")) return resume();
  if (args.is(0, "ENABLE")) return enable(args);
  if (args.is(0, "FK")) return printTool();
  if (args.is(0, "GRAVITY")) return printGravity(args);
  if (args.is(0, "GRIP")) return grip(args);
  if (args.is(0, "TOUCH")) return touchCommand(args);
  if (args.is(0, "PULSE")) return pulse(args);
  if (args.is(0, "CAL")) return calibrate(args);
  if (args.is(0, "IK")) return moveTool(args, false);
  if (args.is(0, "LINE")) return moveTool(args, true);

  if (args.is(0, "SPEED")) {
    float v;
    if (!args.numbers(1, &v, 1) || v < 0.1f || v > 1) return say("ERR usage: SPEED 0.1..1");
    speed_ = v;
    return say("OK speed %.2f", v);
  }
  if (args.is(0, "ELBOW")) {
    float v;
    if (!args.numbers(1, &v, 1) || (v != 0 && v != 1)) return say("ERR usage: ELBOW 0/1");
    elbowUp_ = v == 1;
    return say("OK elbow %s", elbowUp_ ? "up" : "down");
  }
  if (args.is(0, "HOME") || args.is(0, "Q")) {
    float to[6] = {};
    if (args.is(0, "Q")) {
      if (!args.numbers(1, to, 6)) return say("ERR usage: Q q1 q2 q3 q4 q5 q6 (deg)");
      for (float& a : to) a *= DEG;
    }
    if (!readyToMove()) return;
    if (!cal_.confirmed) return say("ERR calibration is not saved, see CAL");
    return moveJoints(to);
  }
  if (args.is(0, "J")) {
    int i;
    float step;
    if (args.count != 3 || !args.index(1, 6, i) || !args.number(2, step)) return say("ERR usage: J 1..6 step_deg");
    if (!readyToMove()) return;
    if (!cal_.confirmed && fabsf(step) > UNCONFIRMED_STEP)
      return say("ERR calibration is not saved: steps up to %.0f deg", UNCONFIRMED_STEP);
    float to[6];
    memcpy(to, q_, sizeof(to));
    to[i] += step * DEG;
    return moveJoints(to);
  }
  say("ERR unknown command, see firmware/README.md");
}

// ---------------------------------------------------------------- цикл управления

// Момент снимается сразу: держать нечем или держать дальше опасно.
void Arm::release(const char* reason) {
  storePose();
  const bool ok = hw_.resetDriver();
  hw_.setRail(false);
  memset(on_, 0, sizeof(on_));
  dirty_ = false;
  state_ = ok ? State::DISABLED : State::NO_DRIVER;
  say("FAULT %s, servos released", reason);
}

void Arm::watchPower(float dt) {
  const bool before = measured_;
  measured_ = hw_.readPower(power_);
  if (!outputsOn()) return;
  if (!measured_) {
    if (before) {  // без измерений рука держит, но сама дальше не едет
      say("ERR power board does not answer");
      if (state_ != State::STOPPED) stop();
    }
    return;
  }
  if (power_.stopPressed) return release("emergency stop");
  if (enabled_ > 0 && power_.volts < RAIL_LOW) return release("servo supply is low");
  // Губки сжали предмет раньше заданной ширины: дальше не давим, иначе серво встанет под полный ток.
  // Когда силу держат по пальцам, вместо остановки снижаем силу: см. holdGrip.
  const float closing = gripMode_ == GripMode::HOLD ? 0 : (gripTarget_ - gripPulse_) * (cal_.gripClosed - cal_.gripOpen);
  overTouch_ = closing > 0 && power_.amps[6] > robot::GRIPPER_TOUCH_CURRENT ? overTouch_ + 1 : 0;
  if (overTouch_ == TOUCH_TICKS) {
    gripPulse_ -= copysignf(GRIP_BACK, gripTarget_ - gripPulse_);
    freezeGrip();
    dirty_ = true;
    say("DONE grip holds at %.1f mm%s", gripWidth() * 1000, fingers_ ? " by current: the object is not on both pads" : "");
  }
  for (int i = 0; i < CHANNELS; i++) {
    const float limit = i < 6 ? robot::JOINTS[i].currentLimit : robot::GRIPPER_CURRENT_LIMIT;
    const float was = overload_[i];
    overload_[i] = power_.amps[i] > limit ? was + dt : fmaxf(0, was - dt);
    if (overload_[i] >= robot::OVERLOAD_OFF) return release(i < 6 ? "overload" : "gripper overload");
    if (was < robot::OVERLOAD_STOP && overload_[i] >= robot::OVERLOAD_STOP) {
      say("ERR overload of channel %d: %.2f A, limit %.2f", i + 1, power_.amps[i], limit);
      if (state_ != State::STOPPED) stop();
    }
  }
}

void Arm::tick(float dt) {
  watchPower(dt);
  watchFingers();
  if (state_ == State::ENABLING) {
    enableTimer_ += dt;
    if (enableTimer_ >= ENABLE_PAUSE) {
      enableTimer_ = 0;
      if (enabled_ < CHANNELS) {
        on_[enabled_++] = true;
        dirty_ = true;
      } else {
        state_ = State::IDLE;
        storePose();
        say("DONE enabled, speed %.2f", speed_);
      }
    }
  } else if (state_ == State::MOVING) {
    if (stepMove(move_, dt, q_)) {
      dirty_ = true;
      if (finished(move_)) {
        state_ = State::IDLE;
        storePose();
        say("DONE");
      }
    } else {
      say("ERR lost the line solution");
      stop();
    }
  }
  if (state_ == State::IDLE || state_ == State::MOVING) moveGrip(dt);
  updateOutputs();
}

void Arm::storePose() {
  SavedPose pose;
  memcpy(pose.q, q_, sizeof(q_));
  pose.gripPulse = gripPulse_;
  if (!hw_.savePose(pose)) say("ERR pose was not saved to flash");
}

void Arm::updateOutputs() {
  if (!dirty_ || !outputsOn()) return;
  float us[CHANNELS];
  for (int i = 0; i < 6; i++) us[i] = clamp(angleToPulse(cal_.joints[i], q_[i]), PULSE_MIN, PULSE_MAX);
  us[6] = clamp(gripPulse_, PULSE_MIN, PULSE_MAX);
  if (hw_.writePulses(us, on_)) {
    dirty_ = false;
    writeErrors_ = 0;
  } else if (++writeErrors_ >= MAX_WRITE_ERRORS) {
    state_ = State::NO_DRIVER;
    say("ERR lost PCA9685: servos may still hold the arm, support it and send RESUME");
  }
}
