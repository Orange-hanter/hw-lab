// Состояния руки и текстовый протокол. Железо спрятано за Hardware, поэтому всё это
// проверяется на компьютере (firmware/test).
#pragma once
#include "calibration.hpp"
#include "motion.hpp"
#include "touch.hpp"

inline constexpr int CHANNELS = 7;  // шесть суставов и схват

struct SavedPose {
  float q[6];
  float gripPulse;
};

enum class DriverStatus { ABSENT, OUTPUTS_OFF, OUTPUTS_ACTIVE };

// Плата roboarm-ctrl: ток каждого серво, напряжение шины серво, кнопка аварийного останова.
struct Power {
  float amps[CHANNELS];
  float volts;
  bool stopPressed;
};

class Hardware {
 public:
  virtual ~Hardware() = default;
  virtual DriverStatus driverStatus() = 0;  // только чтение: выходы не меняются
  virtual bool resetDriver() = 0;           // 50 Гц, все каналы выключены
  virtual bool writePulses(const float us[CHANNELS], const bool on[CHANNELS]) = 0;
  virtual bool loadCalibration(Calibration& calibration) = 0;
  virtual bool saveCalibration(const Calibration& calibration) = 0;
  virtual bool loadPose(SavedPose& pose) = 0;
  virtual bool savePose(const SavedPose& pose) = 0;
  virtual void print(const char* line) = 0;
  // Сборка из готовых модулей этого не умеет: питание серво есть всегда, измерений нет.
  virtual void setRail(bool) {}
  virtual bool readPower(Power&) { return false; }
  // Пальцы roboarm-touch; false — их нет или они не ответили.
  virtual bool readTouch(FingerField (&)[FINGERS]) { return false; }
  virtual bool loadTouch(TouchCalib&) { return false; }
  virtual bool saveTouch(const TouchCalib&) { return false; }
};

enum class State {
  NO_DRIVER,  // PCA9685 не отвечает
  FAULT,      // плата перезагрузилась, а серво держат старую позу
  DISABLED,   // импульсов нет, рука свободна
  ENABLING,   // каналы включаются по одному
  IDLE,
  MOVING,
  STOPPED,    // STOP: поза удерживается, движения запрещены до RESUME
};

// Что делает схват: идёт к ширине; снимает ноль пальцев; сходится до касания; держит силу.
enum class GripMode { WIDTH, ZERO, CLOSE, HOLD };

class Arm {
 public:
  explicit Arm(Hardware& hardware) : hw_(hardware), cal_(defaultCalibration()) {}

  void begin();
  void handle(const char* line);  // одна команда
  void tick(float dt);            // один цикл управления

  State state() const { return state_; }
  const float* q() const { return q_; }
  GripMode gripMode() const { return gripMode_; }

 private:
  struct Args;
  bool outputsOn() const { return state_ >= State::ENABLING; }
  bool readyToMove();
  void say(const char* format, ...) __attribute__((format(printf, 2, 3)));
  void connectDriver();
  void enable(const Args& args);
  void resume();
  void stop();
  void disable();
  void start(PlanResult plan, const Move& move);
  void moveJoints(const float to[6]);
  void moveTool(const Args& args, bool line);
  void grip(const Args& args);
  void pulse(const Args& args);
  void calibrate(const Args& args);
  void printStatus();
  void printTool();
  void printGravity(const Args& args);
  void printCalibration();
  void storePose();
  void updateOutputs();
  void release(const char* reason);
  void watchPower(float dt);
  void watchFingers();
  void finishZero();
  void touchCommand(const Args& args);
  void printTouch();
  void moveGrip(float dt);
  void closeGrip(float dt);
  void holdGrip(float dt);
  void freezeGrip();
  float gripWidth() const;  // м, по импульсу

  Hardware& hw_;
  Calibration cal_;
  State state_ = State::NO_DRIVER;
  float q_[6] = {};
  bool poseKnown_ = false;  // q_ — сохранённая или текущая поза, а не нули по умолчанию
  float gripPulse_ = 0, gripTarget_ = 0;
  Move move_{};
  float speed_ = 0.2f;
  bool elbowUp_ = true;
  bool on_[CHANNELS] = {};
  int enabled_ = 0;
  float enableTimer_ = 0;
  bool dirty_ = false;  // импульсы изменились и ещё не ушли в драйвер
  int writeErrors_ = 0;
  Power power_{};
  bool measured_ = false;
  int overTouch_ = 0;  // циклов подряд ток схвата выше порога касания

  Touch touch_;
  GripMode gripMode_ = GripMode::WIDTH;
  bool fingers_ = false, zeroing_ = false, saveZero_ = false, guard_ = true;
  int fingerMisses_ = 0;
  bool seen_[FINGERS] = {};
  float wantForce_ = 0, forceCap_ = 0;      // Н на палец
  float firstWidth_ = 0, firstTravel_ = 0;  // м, в момент касания обоими пальцами
  bool held_ = false, adjusting_ = false, slipSaid_ = false;
  int steady_ = 0, lost_ = 0, hot_ = 0;     // циклов подряд: сила на месте, предмета нет, ток велик
  float guardBase_[FINGERS] = {};  // Н, было в начале движения
  float overload_[CHANNELS] = {};  // с, сколько ток держится выше предела
};
