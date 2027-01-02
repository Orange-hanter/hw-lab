// Сенсорные пальцы: поле магнита под накладкой → сила нажатия и сдвиг. Формула и числа — mech/touch.py.
#pragma once

inline constexpr int FINGERS = 2;  // 0 левый, 1 правый

// Поле у датчика, мТл: z — ось магнита, положительна у северного полюса; x, y — вдоль накладки.
struct FingerField { float x, y, z; };

struct TouchCalib {
  float gain[FINGERS] = {1, 1};  // во сколько раз накладка жёстче расчётной
  float rest[FINGERS] = {};      // мТл, поле свободной накладки при TOUCH ZERO; 0 — ещё не снимали
};
bool touchCalibOk(const TouchCalib& c);

struct FingerForce { float normal, shear; };  // Н

enum class ZeroResult { OK, NO_MAGNET, SHAKING, PRESSED };

class Touch {
 public:
  TouchCalib calib;

  // gap — раскрытие губок, м: магнит соседнего пальца ослабляет поле своего, при сведённых губках на 7 %.
  void addZero(const FingerField (&field)[FINGERS], float gap);
  void dropZero() { samples_ = 0; }
  int samples() const { return samples_; }
  // Среднее накопленных отсчётов становится нулём; finger — на каком пальце не вышло.
  // compare — сверить с calib.rest: после перезагрузки в губках может быть предмет.
  ZeroResult finishZero(int& finger, bool compare);
  bool zeroed() const { return zeroed_; }
  float rest(int i) const { return rest_[i]; }

  void update(const FingerField (&field)[FINGERS], float gap);
  const FingerForce& operator[](int i) const { return force_[i]; }
  float mean() const { return (force_[0].normal + force_[1].normal) / 2; }
  float travel(int i) const { return travel_[i]; }  // м, насколько вдавлена накладка

 private:
  float sum_[FINGERS][3] = {}, low_[FINGERS] = {}, high_[FINGERS] = {}, gapSum_ = 0;
  int samples_ = 0;
  bool zeroed_ = false;
  float rest_[FINGERS] = {};                           // мТл, поле своего магнита без нажатия
  float ratioX_[FINGERS] = {}, ratioY_[FINGERS] = {};  // x/z и y/z без нажатия: магнит и чип стоят не точно
  float travel_[FINGERS] = {};
  FingerForce force_[FINGERS] = {};
};
