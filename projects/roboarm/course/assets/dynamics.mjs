// Динамика RoboArm: гравитационный вектор и FABRIK.
//
// Эти функции зеркалируют C++ код из docs/mechanics-dynamics.html и
// docs/inverse-kinematics.html. Тесты в tests/dynamics.test.mjs проверяют,
// что числовые примеры в документации действительно сходятся.
//
// Единицы: длины в метрах, массы в килограммах, моменты в Н·м.
// Размеры, массы и приводы берутся из robot.json.

import robot from './robot.json' with { type: 'json' };

const NM_PER_KGCM = 0.0980665;

export const DEFAULT_DYNAMICS = Object.freeze({
  L2: robot.linksMm.L2 / 1000,
  L3: robot.linksMm.L3 / 1000,
  L4: robot.linksMm.L4 / 1000,
  m2: robot.massesKg.upperArm,
  m3: robot.massesKg.forearm,
  mRoll: robot.massesKg.forearmRoll,         // серво θ4 с креплением
  dRoll: robot.forearmRollOffsetMm / 1000,   // от оси локтя до его центра масс
  m4: robot.massesKg.wrist,
  mGripper: robot.massesKg.gripper,          // точечная масса в TCP: оценка с запасом
  g:  9.81,
});

// Пиковый момент серво на шине питания руки. Если шина ниже паспортного напряжения,
// момент уменьшается пропорционально — это оценка, а не данные производителя.
export function servoTorque(name, voltage = robot.supplyVoltage) {
  const { stallTorqueKgCm, ratedVoltage } = robot.servos[name];
  return stallTorqueKgCm * NM_PER_KGCM * Math.min(1, voltage / ratedVoltage);
}

const jointTorque = (id) => servoTorque(robot.joints.find((joint) => joint.id === id).servo);

export const JOINT_TORQUES = Object.freeze({
  shoulder: jointTorque('theta2'),
  elbow: jointTorque('theta3'),
  forearmRoll: jointTorque('theta4'),
  wrist: jointTorque('theta5'),
});

// Гравитационные моменты в суставах 2–5. Формулы (21а–б) из mechanics-dynamics.html.
// q = [θ1..θ6]; θ1 и θ6 на гравитационный момент не влияют.
export function gravityTorques(q, mPayload, model = DEFAULT_DYNAMICS) {
  const [, theta2, theta3, theta4 = 0, theta5 = 0] = q;
  const { L2, L3, L4, m2, m3, mRoll, dRoll, m4, mGripper, g } = model;
  const mTcp = mGripper + mPayload;
  const c23 = Math.cos(theta2 + theta3);
  const s23 = Math.sin(theta2 + theta3);
  const c4 = Math.cos(theta4);
  const c5 = Math.cos(theta5);
  const s5 = Math.sin(theta5);

  const A = m2 * (L2 / 2) + (m3 + mRoll + m4 + mTcp) * L2;
  const B = m3 * (L3 / 2) + mRoll * dRoll + (m4 + mTcp) * L3;
  const C = m4 * (L4 / 2) + mTcp * L4;

  // Горизонтальный вынос инструмента в плоскости руки.
  const tool = C * (c23 * c5 - s23 * c4 * s5);
  return {
    G2: g * (A * Math.cos(theta2) + B * c23 + tool),
    G3: g * (B * c23 + tool),
    G4: -g * C * c23 * Math.sin(theta4) * s5,
    G5: g * C * (c23 * c4 * c5 - s23 * s5),
    leverArms: { A, B, C },
  };
}

// Доля пикового момента серво, которую занимает гравитация (1 = привод на пределе).
export function gravityMargin(G, stallTorques = JOINT_TORQUES) {
  return {
    shoulder: G.G2 / stallTorques.shoulder,
    elbow: G.G3 / stallTorques.elbow,
    forearmRoll: G.G4 / stallTorques.forearmRoll,
    wrist: G.G5 / stallTorques.wrist,
  };
}

// ─── FABRIK ────────────────────────────────────────────────────────────────

// Точка на расстоянии `length` от `from` в направлении `to`.
// Защищена от деления на 0: если from == to, возвращает from.
function stepAlong(from, to, length) {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const dz = to.z - from.z;
  const len = Math.sqrt(dx * dx + dy * dy + dz * dz);
  if (len < 1e-9) return { ...from };
  const k = length / len;
  return { x: from.x + dx * k, y: from.y + dy * k, z: from.z + dz * k };
}

function dist(a, b) {
  const dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z;
  return Math.sqrt(dx * dx + dy * dy + dz * dz);
}

// p[0]=база, p[n]=TCP; l[i] — длина звена от p[i-1] до p[i].
// Возвращает { converged, iter, points, error } — состояние после остановки.
export function fabrik(initialPoints, linkLengths, target, options = {}) {
  const { eps = 1e-4, maxIter = 30 } = options;
  const p = initialPoints.map(pt => ({ ...pt }));
  const n = p.length - 1;
  const base = { ...p[0] };

  const totalReach = linkLengths.slice(1).reduce((s, x) => s + x, 0);
  if (dist(base, target) > totalReach + eps) {
    return { converged: false, iter: 0, points: p, error: Infinity, reason: 'unreachable' };
  }

  for (let iter = 1; iter <= maxIter; iter++) {
    // Forward pass: тянем хвост к цели, длины сохраняем.
    p[n] = { ...target };
    for (let i = n - 1; i >= 0; i--) {
      p[i] = stepAlong(p[i + 1], p[i], linkLengths[i + 1]);
    }
    // Backward pass: возвращаем базу на место.
    p[0] = { ...base };
    for (let i = 1; i <= n; i++) {
      p[i] = stepAlong(p[i - 1], p[i], linkLengths[i]);
    }
    const err = dist(p[n], target);
    if (err < eps) {
      return { converged: true, iter, points: p, error: err };
    }
  }
  return { converged: false, iter: maxIter, points: p, error: dist(p[n], target), reason: 'max_iter' };
}
