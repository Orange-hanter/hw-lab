# Логика руки без зависимостей от ESP-IDF: её же собирает firmware/test на обычном компьютере.
# model/robot_model.hpp создаёт firmware/gen_params.py из params.py.
idf_component_register(
  SRCS kinematics.cpp calibration.cpp safety.cpp motion.cpp touch.cpp arm.cpp
  INCLUDE_DIRS include model)
