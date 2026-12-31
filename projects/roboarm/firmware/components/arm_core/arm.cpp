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
constexpr float OVERLOAD_STOP = 1.0f;   // с тока выше предела до остановки
constexpr float OVERLOAD_OFF = 3.0f;    // с до снятия момента: остановка сама по себе ток не снижает
constexpr float RAIL_LOW = 4.8f;        // В, ниже этого серво теряют момент
constexpr float RAIL_DELAY = 0.3f;      // с на заряд ёмкости шины серво до первого канала
constexpr float GRIP_RATE = 600;        // мкс/с
constexpr float GRIP_RATE_TOUCH = 300;  // мкс/с, когда касание ловится по току
constexpr float GRIP_BACK = 12;         // мкс назад после касания: пока ток измерен, импульс успел уйти дальше
constexpr int TOUCH_TICKS = 2;          // циклов подряд
constexpr int MAX_WRITE_ERRORS = 3;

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
  gripTarget_ = gripPulse_;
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
  float width;
  if (!args.numbers(1, &width, 1) || width < 0 || width > GRIP_WIDTH_MM) return say("ERR usage: GRIP 0..%.0f (mm)", GRIP_WIDTH_MM);
  if (state_ != State::MOVING && !readyToMove()) return;
  if (!cal_.confirmed) return say("ERR calibration is not saved, see CAL");
  gripTarget_ = cal_.gripClosed + (cal_.gripOpen - cal_.gripClosed) * width / GRIP_WIDTH_MM;
  say("OK grip %.1f mm", width);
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
  if (i < 6) q_[i] = pulseToAngle(cal_.joints[i], us);
  else gripPulse_ = gripTarget_ = us;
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
}

void Arm::printGravity(const Args& args) {
  float grams = robot::PAYLOAD_MAX * 1000;
  if (args.count > 1 && (!args.numbers(1, &grams, 1) || grams < 0)) return say("ERR usage: GRAVITY [grams]");
  if (!poseKnown_) return say("ERR pose is unknown until ENABLE");
  float g[6];
  gravityTorques(q_, grams / 1000, g);
  for (int i = 1; i < 5; i++) say("G%d %+.3f Nm %.0f%%", i + 1, g[i], fabsf(g[i]) / robot::JOINTS[i].stallTorque * 100);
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
  const float closing = (gripTarget_ - gripPulse_) * (cal_.gripClosed - cal_.gripOpen);
  touch_ = closing > 0 && power_.amps[6] > robot::GRIPPER_TOUCH_CURRENT ? touch_ + 1 : 0;
  if (touch_ == TOUCH_TICKS) {
    gripPulse_ -= copysignf(GRIP_BACK, gripTarget_ - gripPulse_);
    gripTarget_ = gripPulse_;
    dirty_ = true;
    say("DONE grip holds at %.1f mm", (gripPulse_ - cal_.gripClosed) / (cal_.gripOpen - cal_.gripClosed) * GRIP_WIDTH_MM);
  }
  for (int i = 0; i < CHANNELS; i++) {
    const float limit = i < 6 ? robot::JOINTS[i].currentLimit : robot::GRIPPER_CURRENT_LIMIT;
    const float was = overload_[i];
    overload_[i] = power_.amps[i] > limit ? was + dt : fmaxf(0, was - dt);
    if (overload_[i] >= OVERLOAD_OFF) return release(i < 6 ? "overload" : "gripper overload");
    if (was < OVERLOAD_STOP && overload_[i] >= OVERLOAD_STOP) {
      say("ERR overload of channel %d: %.2f A, limit %.2f", i + 1, power_.amps[i], limit);
      if (state_ != State::STOPPED) stop();
    }
  }
}

void Arm::tick(float dt) {
  watchPower(dt);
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
  if ((state_ == State::IDLE || state_ == State::MOVING) && gripPulse_ != gripTarget_) {
    const float step = (measured_ ? GRIP_RATE_TOUCH : GRIP_RATE) * dt;
    gripPulse_ += clamp(gripTarget_ - gripPulse_, -step, step);
    dirty_ = true;
  }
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
