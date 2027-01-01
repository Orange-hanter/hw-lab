// Создано firmware/gen_params.py из params.py. Не править вручную.
#pragma once
#include <cstdint>

namespace robot {
// Метры, килограммы, радианы, Н·м, амперы.
inline constexpr float L1 = 0.09f;
inline constexpr float L2 = 0.105f;
inline constexpr float L3 = 0.115f;
inline constexpr float L4 = 0.105f;
// Сумма m·x всего, что висит за плечом, локтем и кистью, без груза, кг·м.
inline constexpr float LEVER_A = 0.04642f;
inline constexpr float LEVER_B = 0.029336f;
inline constexpr float LEVER_C = 0.006414f;
inline constexpr float PAYLOAD_MAX = 0.2f;
inline constexpr float GRIP_WIDTH = 0.025f;

struct Joint {
  uint8_t channel;
  float min, max;
  float stallTorque;
  float currentLimit;  // дольше этого тока держать нельзя
};
inline constexpr Joint JOINTS[6] = {
    {0, -1.570796f, 1.570796f, 1.078731f, 1.028f},  // θ1 база, MG996R
    {1, -0.3490659f, 1.570796f, 3.138128f, 0.884f},  // θ2 плечо, DS3235
    {2, -1.570796f, 1.570796f, 3.138128f, 0.884f},  // θ3 локоть, DS3235
    {3, -1.570796f, 1.570796f, 1.078731f, 1.028f},  // θ4 поворот предплечья, MG996R
    {4, -1.570796f, 1.570796f, 1.078731f, 1.028f},  // θ5 наклон кисти, MG996R
    {5, -1.570796f, 1.570796f, 0.2157463f, 0.316f},  // θ6 поворот кисти, MG90S
};
inline constexpr uint8_t GRIPPER_CHANNEL = 6;
inline constexpr float GRIPPER_CURRENT_LIMIT = 0.316f;
inline constexpr float GRIPPER_TOUCH_CURRENT = 0.1735f;
// Секунды тока выше предела: до остановки и до снятия момента, обе от начала перегрузки.
inline constexpr float OVERLOAD_STOP = 1.0f;
inline constexpr float OVERLOAD_OFF = 3.0f;

// Сенсорные пальцы: x = TRAVEL·(1 − ∛(B0/B)), сила = STIFF·(x + CUBIC·x³), сдвиг = SHEAR·(Bx/B − в покое); mech/touch.py.
inline constexpr float TOUCH_TRAVEL = 0.0034f;
inline constexpr float TOUCH_STIFF = 2600.0f;
inline constexpr float TOUCH_CUBIC = 3830000.0f;
inline constexpr float TOUCH_SHEAR = 29.5f;
inline constexpr float TOUCH_CROSS = 3.42e-08f;
inline constexpr float TOUCH_CROSS_D = 0.0078f;
inline constexpr float TOUCH_ON = 0.15f;
inline constexpr float MU_PAD = 0.6f;
inline constexpr float GRIP_FORCE = 1.5f;
inline constexpr float GRIP_FORCE_MAX = 3.0f;

// Запретные зоны: цилиндр базы, стол.
inline constexpr float BASE_RADIUS = 0.085f;
inline constexpr float BASE_HEIGHT = 0.11f;
inline constexpr float WRIST_LOW = 0.035f;
struct ToolPoint { float x, y, z, table; };  // от центра кисти; table — наименьшая высота над столом
inline constexpr ToolPoint TOOL_POINTS[8] = {
    {0.117f, 0.021f, -0.009f, 0.003f},
    {0.117f, -0.021f, -0.009f, 0.003f},
    {0.117f, 0.021f, 0.009f, 0.003f},
    {0.117f, -0.021f, 0.009f, 0.003f},
    {0.092f, 0.027f, -0.013f, 0.003f},
    {0.092f, -0.027f, -0.013f, 0.003f},
    {0.081f, 0.018f, 0.038f, 0.003f},
    {0.081f, -0.018f, 0.038f, 0.003f},
};
}  // namespace robot
