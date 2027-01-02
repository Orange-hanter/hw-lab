// Эталон для course_test.cpp: позы, посчитанные той же моделью, на которой работают уроки и playground.
// Строка: 6 углов, TCP в мм, матрица 3×3, G2..G5 при грузе 200 г.
import { JOINTS, forwardKinematics } from '../../course/assets/playground-kinematics.mjs';
import { gravityTorques } from '../../course/assets/dynamics.mjs';

let seed = 42;
const random = () => {  // mulberry32: одинаковая выборка при каждом запуске
  seed = (seed + 0x6D2B79F5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

for (let k = 0; k < 2000; k++) {
  const q = JOINTS.map(({ min, max }) => min + random() * (max - min));
  const { tcp, R } = forwardKinematics(q);
  const { G2, G3, G4, G5 } = gravityTorques(q, 0.2);
  console.log([...q, tcp.x, tcp.y, tcp.z, ...R.flat(), G2, G3, G4, G5].map((v) => v.toFixed(9)).join(' '));
}
