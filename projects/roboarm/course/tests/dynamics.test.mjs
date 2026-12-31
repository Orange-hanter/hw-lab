import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_DYNAMICS, JOINT_TORQUES, fabrik, gravityMargin, gravityTorques, servoTorque,
} from '../assets/dynamics.mjs';
import { forwardKinematics } from '../assets/playground-kinematics.mjs';

const ZERO = [0, 0, 0, 0, 0, 0];

const closeTo = (actual, expected, eps = 1e-3) => {
  assert.ok(Math.abs(actual - expected) <= eps,
    `expected ${actual.toFixed(6)} to be within ${eps} of ${expected}`);
};

// ─── gravityTorques: проверка числового примера из mechanics-dynamics.html ──

test('gravityTorques: horizontal pose with 200g payload matches doc example', () => {
  // mechanics-dynamics.html, секция 7.1: все углы 0, груз 0.20 кг
  const G = gravityTorques(ZERO, 0.20);
  closeTo(G.G2, 1.244);
  closeTo(G.G3, 0.606);
  closeTo(G.G4, 0);
  closeTo(G.G5, 0.191);
});

test('gravityTorques: forearm roll is loaded only when the wrist is bent', () => {
  const half = Math.PI / 2;
  closeTo(gravityTorques([0, 0, 0, half, 0, 0], 0.20).G4, 0);
  closeTo(Math.abs(gravityTorques([0, 0, 0, half, half, 0], 0.20).G4), 0.191);
});

test('gravityTorques: equals the derivative of potential energy in any pose', () => {
  const m = DEFAULT_DYNAMICS;
  const payload = 0.15;
  const model = { L1: 0, L2: m.L2, L3: m.L3, L4: m.L4 };
  const energy = (q) => {
    const pose = forwardKinematics(q, model);
    const along = (a, b, t) => a.z + (b.z - a.z) * t;
    return m.g * (
      m.m2 * along(pose.shoulder, pose.elbow, 0.5)
      + m.m3 * along(pose.elbow, pose.wrist, 0.5)
      + m.mRoll * along(pose.elbow, pose.wrist, m.dRoll / m.L3)
      + m.m4 * along(pose.wrist, pose.tcp, 0.5)
      + (m.mGripper + payload) * pose.tcp.z
    );
  };
  const h = 1e-5;
  for (const q of [[0.4, 0.7, -1.1, 0.9, 0.6, -0.3], [-1, 1.2, 0.4, -1.3, -0.8, 1], [0, -0.3, 1.5, 0.2, 1.4, 0]]) {
    const G = gravityTorques(q, payload);
    ['G2', 'G3', 'G4', 'G5'].forEach((name, i) => {
      const shifted = (sign) => q.map((angle, j) => (j === i + 1 ? angle + sign * h : angle));
      closeTo(G[name], (energy(shifted(1)) - energy(shifted(-1))) / (2 * h), 1e-7);
    });
  }
});

test('gravityTorques: vertical-up pose (θ2=π/2) has G2 ≈ 0', () => {
  // Когда плечо вертикально, гравитационный момент на нём почти нулевой.
  closeTo(gravityTorques([0, Math.PI / 2, 0, 0, 0, 0], 0.20).G2, 0, 2e-3);
});

test('gravityTorques: payload increase scales G2 monotonically', () => {
  const a = gravityTorques(ZERO, 0).G2;
  const b = gravityTorques(ZERO, 0.10).G2;
  const c = gravityTorques(ZERO, 0.20).G2;
  assert.ok(a < b && b < c, `G2 should grow with payload: ${a} < ${b} < ${c}`);
});

test('gravityTorques: G3 ≤ G2 and G5 ≤ G3 for horizontal pose', () => {
  // Иерархия моментов: дистальные суставы несут меньшую массу.
  const G = gravityTorques(ZERO, 0.20);
  assert.ok(G.G5 < G.G3 && G.G3 < G.G2, `expected G5 < G3 < G2, got ${G.G5}, ${G.G3}, ${G.G2}`);
});

test('gravityMargin uses the servos installed on each joint', () => {
  // DS3235 на плече: 32 кг·см при 6 В. MG996R на локте, предплечье и кисти: 11 кг·см.
  closeTo(JOINT_TORQUES.shoulder, 3.138);
  closeTo(JOINT_TORQUES.elbow, 1.079);
  closeTo(JOINT_TORQUES.forearmRoll, 1.079);
  closeTo(JOINT_TORQUES.wrist, 1.079);

  const m = gravityMargin(gravityTorques(ZERO, 0.20));
  closeTo(m.shoulder, 0.397);
  closeTo(m.elbow, 0.561);
  closeTo(m.wrist, 0.177);
});

test('MG996R cannot hold the shoulder in the horizontal pose with 200g', () => {
  assert.ok(gravityTorques(ZERO, 0.20).G2 > servoTorque('MG996R'));
});

// ─── FABRIK: проверка сходимости ────────────────────────────────────────

test('fabrik: converges to reachable target preserving link lengths', () => {
  const p = [
    { x: 0, y: 0, z: 0 },
    { x: 0.1, y: 0, z: 0 },
    { x: 0.2, y: 0, z: 0 },
    { x: 0.3, y: 0, z: 0 },
  ];
  const l = [0, 0.1, 0.1, 0.1];
  const target = { x: 0.15, y: 0.10, z: 0 };
  const r = fabrik(p, l, target, { eps: 1e-4, maxIter: 20 });

  assert.equal(r.converged, true, `should converge, got: ${r.reason ?? 'ok'}`);
  assert.ok(r.iter <= 10, `should converge fast, took ${r.iter} iter`);
  closeTo(r.error, 0, 1e-4);
  // Длины звеньев сохранены
  for (let i = 1; i < r.points.length; i++) {
    const dx = r.points[i].x - r.points[i - 1].x;
    const dy = r.points[i].y - r.points[i - 1].y;
    const dz = r.points[i].z - r.points[i - 1].z;
    closeTo(Math.sqrt(dx * dx + dy * dy + dz * dz), l[i], 1e-4);
  }
});

test('fabrik: returns unreachable for target beyond total reach', () => {
  const p = [{ x: 0, y: 0, z: 0 }, { x: 0.1, y: 0, z: 0 }, { x: 0.2, y: 0, z: 0 }];
  const l = [0, 0.1, 0.1];  // суммарный размах 0.2 м
  const r = fabrik(p, l, { x: 1.0, y: 0, z: 0 }, { eps: 1e-4 });
  assert.equal(r.converged, false);
  assert.equal(r.reason, 'unreachable');
});

test('fabrik: handles degenerate initial pose (all points at origin)', () => {
  // Стартуем из вырожденной начальной геометрии: stepAlong должен не делить на 0.
  const p = [{ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 0 }];
  const l = [0, 0.1, 0.1];
  const target = { x: 0.15, y: 0, z: 0 };
  // С одинаковыми точками первая итерация может «застрять» — это документированное
  // ограничение FABRIK. Проверяем только, что нет NaN/исключения.
  const r = fabrik(p, l, target, { eps: 1e-4, maxIter: 10 });
  assert.ok(Number.isFinite(r.error), `error should be finite, got ${r.error}`);
});
