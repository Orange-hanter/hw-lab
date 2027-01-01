# Проверка arm_core на обычном компьютере, без ESP-IDF и платы.
cmake_minimum_required(VERSION 3.22)
project(roboarm_test CXX)
set(CMAKE_CXX_STANDARD 20)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

# course_test: ядро с учебной моделью курса против её же реализации на JS (reference.mjs).
# arm_test: то же ядро с размерами настоящей руки из params.py и плата питания.
set(root ${CMAKE_CURRENT_LIST_DIR}/../..)
set(generator ${CMAKE_CURRENT_LIST_DIR}/../gen_params.py)
set(gen ${CMAKE_CURRENT_BINARY_DIR}/course/robot_model.hpp)
add_custom_command(
  OUTPUT ${gen}
  COMMAND Python3::Interpreter ${generator} --course ${gen}
  DEPENDS ${root}/course/assets/robot.json ${root}/params.py ${generator})

file(GLOB core ${CMAKE_CURRENT_LIST_DIR}/../components/arm_core/*.cpp)
add_executable(course_test course_test.cpp ${core} ${gen})
target_include_directories(course_test PRIVATE ../components/arm_core/include ${CMAKE_CURRENT_BINARY_DIR}/course)
add_executable(arm_test arm_test.cpp ${core})
target_include_directories(arm_test PRIVATE ../components/arm_core/include ../components/arm_core/model)

# Драйверы PCA9685, INA3221 и TMAG5273 против моделей чипов из stubs/.
add_executable(driver_test driver_test.cpp ../components/servo_driver/pca9685.cpp ../components/power_board/power_monitor.cpp
  ../components/finger_touch/finger_touch.cpp)
target_include_directories(driver_test PRIVATE stubs ../components/servo_driver/include ../components/power_board/include ../components/finger_touch/include)

foreach(target course_test arm_test driver_test)
  target_compile_options(${target} PRIVATE -Wall -Wextra -Werror -Wno-missing-field-initializers -g -fsanitize=address,undefined -fno-sanitize-recover=all)
  target_link_options(${target} PRIVATE -fsanitize=address,undefined)
endforeach()
