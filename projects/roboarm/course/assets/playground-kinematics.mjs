// Кинематика RoboArm, 6 DOF. Углы в радианах, длины в миллиметрах.
//
// Нулевая поза: рука вытянута вдоль +X, ось Z смотрит вверх, положительный наклон поднимает звено.
//   R = Rz(θ1) · P(θ2 + θ3) · Rx(θ4) · P(θ5) · Rx(θ6),  где P(a) = Ry(−a)
// Оси θ4, θ5 и θ6 пересекаются в центре кисти, поэтому положение и ориентация решаются отдельно.
import robot from './robot.json' with { type: 'json' };

export const DEFAULT_MODEL = Object.freeze({ ...robot.linksMm });

export const degToRad = (degrees) => degrees * Math.PI / 180;
export const radToDeg = (radians) => radians * 180 / Math.PI;

export const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export const normalizeAngle = (angle) => {
  let result = angle;
  while (result <= -Math.PI) result += 2 * Math.PI;
  while (result > Math.PI) result -= 2 * Math.PI;
  return result;
};

const EPSILON = 1e-6;

const multiply = (a, b) => a.map((row) => [0, 1, 2].map((j) => row[0] * b[0][j] + row[1] * b[1][j] + row[2] * b[2][j]));
const transpose = (m) => [0, 1, 2].map((i) => [m[0][i], m[1][i], m[2][i]]);
const chain = (...matrices) => matrices.reduce(multiply);

export const rotX = (a) => [[1, 0, 0], [0, Math.cos(a), -Math.sin(a)], [0, Math.sin(a), Math.cos(a)]];
export const rotZ = (a) => [[Math.cos(a), -Math.sin(a), 0], [Math.sin(a), Math.cos(a), 0], [0, 0, 1]];
// Наклон в плоскости руки: положительный угол поднимает ось X.
export const pitchUp = (a) => [[Math.cos(a), 0, -Math.sin(a)], [0, 1, 0], [Math.sin(a), 0, Math.cos(a)]];

export const JOINTS = Object.freeze(robot.joints.map((joint) => Object.freeze({
  id: joint.id,
  name: joint.name,
  min: degToRad(joint.limitsDeg[0]),
  max: degToRad(joint.limitsDeg[1]),
})));

// Суставы, для которых угол выходит за лимит. Пустой массив — поза допустима.
export const findLimitViolations = (q, joints = JOINTS) => joints.flatMap((joint, index) => (
  q[index] < joint.min - 1e-9 || q[index] > joint.max + 1e-9
    ? [{ ...joint, index, angle: q[index] }]
    : []
));

export const branchOf = (q) => (q[2] > 0 ? 'elbow-down' : 'elbow-up');

const preset = (id, label, degrees) => Object.freeze({ id, label, q: Object.freeze(degrees.map(degToRad)) });

export const PLAYGROUND_PRESETS = Object.freeze([
  preset('zero', 'Ноль', [0, 0, 0, 0, 0, 0]),
  preset('up', 'Вверх', [0, 90, 0, 0, 0, 0]),
  preset('side', 'Вбок', [90, 0, 0, 0, 0, 0]),
  preset('elbow-up', 'Локоть вверх', [0, 35, -70, 0, 35, 0]),
  preset('pick', 'Взять со стола', [0, 50, -85, 0, -55, 0]),
  preset('tilted', 'Инструмент вбок', [20, 50, -70, 60, 50, -30]),
  preset('near-singularity', 'Почти сингулярность', [0, 4, -7, 0, 3, 0]),
]);

const azimuthOf = (x, y) => (Math.hypot(x, y) < EPSILON ? 0 : Math.atan2(y, x));

// Матрица ориентации инструмента. yaw отсчитывается от направления «ось базы → TCP»:
// при yaw = 0 рука остаётся в одной вертикальной плоскости, и θ4 = 0.
export const toolRotation = ({ x, y, phi = 0, yaw = 0, roll = 0 }) => (
  chain(rotZ(azimuthOf(x, y) + yaw), pitchUp(phi), rotX(roll))
);

// Обратное преобразование: углы инструмента по матрице и положению TCP.
export const toolAngles = (R, tcp) => {
  const azimuth = azimuthOf(tcp.x, tcp.y);
  const horizontal = Math.hypot(R[0][0], R[1][0]);
  const phi = Math.atan2(R[2][0], horizontal);
  const heading = horizontal < EPSILON ? azimuth : Math.atan2(R[1][0], R[0][0]);
  const rest = multiply(transpose(multiply(rotZ(heading), pitchUp(phi))), R);
  return {
    phi,
    yaw: normalizeAngle(heading - azimuth),
    roll: Math.atan2(rest[2][1], rest[1][1]),
  };
};

export const forwardKinematics = (q, model = DEFAULT_MODEL) => {
  const [theta1, theta2, theta3, theta4 = 0, theta5 = 0, theta6 = 0] = q;
  const shoulder = { r: 0, z: model.L1 };
  const elbow = {
    r: model.L2 * Math.cos(theta2),
    z: model.L1 + model.L2 * Math.sin(theta2),
  };
  const wrist = {
    r: elbow.r + model.L3 * Math.cos(theta2 + theta3),
    z: elbow.z + model.L3 * Math.sin(theta2 + theta3),
  };
  const toWorld = (point) => ({
    x: point.r * Math.cos(theta1),
    y: point.r * Math.sin(theta1),
    z: point.z,
  });

  const forearmRotation = multiply(rotZ(theta1), pitchUp(theta2 + theta3));
  const R = chain(forearmRotation, rotX(theta4), pitchUp(theta5), rotX(theta6));
  const wristWorld = toWorld(wrist);
  const tcp = {
    x: wristWorld.x + model.L4 * R[0][0],
    y: wristWorld.y + model.L4 * R[1][0],
    z: wristWorld.z + model.L4 * R[2][0],
  };
  // Проекция TCP на вертикальную плоскость руки.
  const tcpPlanar = { r: tcp.x * Math.cos(theta1) + tcp.y * Math.sin(theta1), z: tcp.z };

  return {
    q: [theta1, theta2, theta3, theta4, theta5, theta6],
    R,
    ...toolAngles(R, tcp),
    planar: { shoulder, elbow, wrist, tcp: tcpPlanar },
    shoulder: toWorld(shoulder),
    elbow: toWorld(elbow),
    wrist: wristWorld,
    tcp,
  };
};

// Центр кисти: от TCP назад на L4 вдоль инструмента. r и z — в плоскости плеча, от его оси.
export const wristCenterFromTcp = (target, model = DEFAULT_MODEL) => {
  const R = target.R ?? toolRotation(target);
  const x = target.x - model.L4 * R[0][0];
  const y = target.y - model.L4 * R[1][0];
  const z = target.z - model.L4 * R[2][0];
  return { x, y, r: Math.hypot(x, y), z: z - model.L1, worldZ: z };
};

export const calculateTargetError = (pose, target) => {
  const dx = target.x - pose.tcp.x;
  const dy = target.y - pose.tcp.y;
  const dz = target.z - pose.tcp.z;
  const delta = multiply(transpose(pose.R), target.R ?? toolRotation(target));
  const sine = Math.hypot(delta[2][1] - delta[1][2], delta[0][2] - delta[2][0], delta[1][0] - delta[0][1]) / 2;
  const cosine = (delta[0][0] + delta[1][1] + delta[2][2] - 1) / 2;

  return {
    dx,
    dy,
    dz,
    // Угол поворота, который совмещает текущую ориентацию с целевой.
    dAngle: Math.atan2(sine, cosine),
    distance: Math.hypot(dx, dy, dz),
  };
};

// Углы кисти из R36 = Rx(θ4)·P(θ5)·Rx(θ6). Два решения: θ5 и −θ5 с разворотом θ4 и θ6 на 180°.
export const wristAngles = (R36, joints = JOINTS) => {
  const sine = Math.hypot(R36[1][0], R36[2][0]);
  if (sine < EPSILON) {
    // θ5 = 0: оси θ4 и θ6 совпали, определена только их сумма.
    return { singular: true, angles: [0, R36[0][0] > 0 ? 0 : Math.PI, Math.atan2(R36[2][1], R36[1][1])] };
  }
  const solutions = [1, -1].map((sign) => [
    Math.atan2(-sign * R36[1][0], sign * R36[2][0]),
    Math.atan2(sign * sine, R36[0][0]),
    Math.atan2(-sign * R36[0][1], -sign * R36[0][2]),
  ]);
  const violations = (angles) => findLimitViolations(angles, joints.slice(3)).length;
  solutions.sort((a, b) => violations(a) - violations(b) || Math.abs(a[0]) - Math.abs(b[0]));
  return { singular: false, angles: solutions[0] };
};

const solve = (target, model, branch) => {
  const R = target.R ?? toolRotation(target);
  const wrist = wristCenterFromTcp({ ...target, R }, model);
  const theta1 = wrist.r < EPSILON ? azimuthOf(target.x, target.y) : Math.atan2(wrist.y, wrist.x);
  const distanceSquared = wrist.r ** 2 + wrist.z ** 2;
  const distance = Math.sqrt(distanceSquared);
  const min = Math.abs(model.L2 - model.L3);
  const max = model.L2 + model.L3;
  const reachability = { min, max, ok: distance >= min - EPSILON && distance <= max + EPSILON };
  if (!reachability.ok) return { R, wrist, theta1, distance, reachability };

  const cosTheta3 = clamp((distanceSquared - model.L2 ** 2 - model.L3 ** 2) / (2 * model.L2 * model.L3), -1, 1);
  const theta3 = (branch === 'elbow-up' ? -1 : 1) * Math.acos(cosTheta3);
  const theta2 = Math.atan2(wrist.z, wrist.r)
    - Math.atan2(model.L3 * Math.sin(theta3), model.L2 + model.L3 * Math.cos(theta3));
  const R36 = multiply(transpose(multiply(rotZ(theta1), pitchUp(theta2 + theta3))), R);
  const { singular, angles } = wristAngles(R36);

  return {
    R,
    wrist,
    theta1,
    distance,
    reachability,
    cosTheta3,
    wristSingular: singular,
    q: [theta1, theta2, theta3, ...angles].map(normalizeAngle),
  };
};

export const inverseKinematics = (target, model = DEFAULT_MODEL, branch = 'elbow-up') => {
  const { wrist, distance, reachability, q, wristSingular } = solve(target, model, branch);
  if (!reachability.ok) {
    return {
      reachable: false,
      reason: `outside workspace: wrist distance ${distance.toFixed(2)} mm is outside ${reachability.min.toFixed(2)}..${reachability.max.toFixed(2)} mm`,
      target,
      wrist,
    };
  }
  return { reachable: true, branch, q, wrist, distance, wristSingular, target };
};

export const explainInverseKinematics = (target, model = DEFAULT_MODEL, branch = 'elbow-up') => {
  const values = solve(target, model, branch);
  const angle = (index) => (values.q ? values.q[index] : null);
  const steps = [
    { id: 'wrist-center', title: 'Центр кисти: отступ от TCP вдоль инструмента', formula: 'p_w = p − L₄·R·x̂', value: values.wrist, unit: 'mm' },
    { id: 'base-yaw', title: 'База поворачивается на центр кисти', formula: 'θ₁ = atan2(y_w, x_w)', value: values.theta1, unit: 'rad' },
    { id: 'reachability', title: 'Проверка треугольника', formula: '|L₂ − L₃| ≤ D ≤ L₂ + L₃', value: values.distance, unit: 'mm' },
    { id: 'elbow-angle', title: 'Угол локтя', formula: 'θ₃ = ± acos((D² − L₂² − L₃²) / (2·L₂·L₃))', value: angle(2), unit: 'rad' },
    { id: 'shoulder-angle', title: 'Угол плеча', formula: 'θ₂ = atan2(z_w, r_w) − atan2(L₃·sin θ₃, L₂ + L₃·cos θ₃)', value: angle(1), unit: 'rad' },
    { id: 'wrist-tilt', title: 'Наклон кисти', formula: 'θ₅ = ± atan2(√(r₂₁² + r₃₁²), r₁₁),  r = R₀₃ᵀ·R', value: angle(4), unit: 'rad' },
    { id: 'forearm-roll', title: 'Поворот предплечья', formula: 'θ₄ = atan2(∓r₂₁, ±r₃₁)', value: angle(3), unit: 'rad' },
    { id: 'tool-roll', title: 'Поворот кисти', formula: 'θ₆ = atan2(∓r₁₂, ∓r₁₃)', value: angle(5), unit: 'rad' },
  ];
  return { solution: inverseKinematics(target, model, branch), steps, values: { ...values, branch } };
};

// Поле рисования плоской схемы: слева плоскость плеча, справа вид сверху.
export const PLAYGROUND_VIEW = Object.freeze({
  width: 800,
  height: 500,
  side: Object.freeze({ x: 250, y: 345, scale: 0.85 }),
  top: Object.freeze({ x: 640, y: 200, scale: 0.46 }),
});

export const sidePoint = ({ r, z }, { side } = PLAYGROUND_VIEW) => ({
  x: side.x + r * side.scale,
  y: side.y - z * side.scale,
});

export const topPoint = ({ x, y }, { top } = PLAYGROUND_VIEW) => ({
  x: top.x + x * top.scale,
  y: top.y - y * top.scale,
});
