import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_MODEL,
  JOINTS,
  PLAYGROUND_PRESETS,
  PLAYGROUND_VIEW,
  branchOf,
  calculateTargetError,
  degToRad,
  explainInverseKinematics,
  findLimitViolations,
  forwardKinematics,
  inverseKinematics,
  sidePoint,
  topPoint,
  wristCenterFromTcp,
} from '../assets/playground-kinematics.mjs';

const closeTo = (actual, expected, epsilon = 1e-9) => {
  assert.ok(Math.abs(actual - expected) <= epsilon, `expected ${actual} to be close to ${expected}`);
};

test('forwardKinematics returns horizontal zero pose', () => {
  const pose = forwardKinematics([0, 0, 0, 0, 0, 0], DEFAULT_MODEL);
  closeTo(pose.tcp.x, DEFAULT_MODEL.L2 + DEFAULT_MODEL.L3 + DEFAULT_MODEL.L4);
  closeTo(pose.tcp.y, 0);
  closeTo(pose.tcp.z, DEFAULT_MODEL.L1);
  closeTo(pose.phi, 0);
});

test('forwardKinematics rotates the planar reach by base yaw', () => {
  const pose = forwardKinematics([degToRad(90), 0, 0, 0, 0, 0], DEFAULT_MODEL);
  closeTo(pose.tcp.x, 0, 1e-9);
  closeTo(pose.tcp.y, DEFAULT_MODEL.L2 + DEFAULT_MODEL.L3 + DEFAULT_MODEL.L4);
  closeTo(pose.tcp.z, DEFAULT_MODEL.L1);
});

test('wristCenterFromTcp backs off along the tool axis', () => {
  const straight = wristCenterFromTcp({ x: 260, y: 0, z: 90, phi: 0 }, DEFAULT_MODEL);
  closeTo(straight.r, 200);
  closeTo(straight.z, 0);
  closeTo(straight.worldZ, 90);
  // inverse-kinematics.html, пример 8: рысканье 30°
  const turned = wristCenterFromTcp({ x: 200, y: 0, z: 120, phi: 0, yaw: degToRad(30) }, DEFAULT_MODEL);
  closeTo(turned.x, 148.0385, 1e-3);
  closeTo(turned.y, -30, 1e-9);
});

test('worked examples of the FK lesson', () => {
  const tcp = (...degrees) => forwardKinematics(degrees.map(degToRad)).tcp;
  const check = (actual, expected) => ['x', 'y', 'z'].forEach((key, i) => closeTo(actual[key], expected[i], 0.06));
  check(tcp(90, 60, -90, 0, 30, 0), [0, 194.8, 133.4]);
  check(tcp(90, 60, -90, 90, 30, 0), [30, 179.8, 107.4]);
  check(tcp(0, 0, 90, 0, -90, 0), [165, 0, 185]);
  // calibration.html: знаки кисти
  check(tcp(0, 0, 0, 0, 90, 0), [200, 0, 150]);
  check(tcp(0, 0, 0, 90, 90, 0), [200, -60, 90]);
});

test('DH table of the lesson gives the same TCP and tool axis', () => {
  const { L1, L2, L3, L4 } = DEFAULT_MODEL;
  const H = Math.PI / 2;
  const table = [[0, H, L1, 0], [L2, 0, 0, 0], [0, H, 0, H], [0, -H, L3, 0], [0, H, 0, 0], [0, 0, L4, 0]];
  const link = ([a, alpha, d, offset], theta) => {
    const [c, s, ca, sa] = [Math.cos(theta + offset), Math.sin(theta + offset), Math.cos(alpha), Math.sin(alpha)];
    return [[c, -s * ca, s * sa, a * c], [s, c * ca, -c * sa, a * s], [0, sa, ca, d], [0, 0, 0, 1]];
  };
  const multiply = (A, B) => A.map((row) => [0, 1, 2, 3].map((j) => row.reduce((sum, v, k) => sum + v * B[k][j], 0)));
  const q = [0.3, 0.5, -0.8, 0.6, 0.7, -0.2];
  const T = table.map((row, i) => link(row, q[i])).reduce(multiply);
  const pose = forwardKinematics(q);
  ['x', 'y', 'z'].forEach((key, i) => {
    closeTo(T[i][3], pose.tcp[key], 1e-9);
    closeTo(T[i][2], pose.R[i][0], 1e-12);
  });
});

test('inverseKinematics restores position and full orientation of random poses', () => {
  let seed = 7;
  const random = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (let i = 0; i < 500; i += 1) {
    const q = JOINTS.map(({ min, max }) => min + random() * (max - min));
    const pose = forwardKinematics(q);
    const target = { ...pose.tcp, phi: pose.phi, yaw: pose.yaw, roll: pose.roll };
    const solution = inverseKinematics(target, DEFAULT_MODEL, branchOf(q));
    assert.equal(solution.reachable, true);
    const error = calculateTargetError(forwardKinematics(solution.q), target);
    closeTo(error.distance, 0, 1e-6);
    closeTo(error.dAngle, 0, 1e-6);
  }
});

test('inverseKinematics flags the wrist singularity instead of returning NaN', () => {
  const solution = inverseKinematics({ x: 260, y: 0, z: 90, phi: 0, roll: degToRad(40) });
  assert.equal(solution.wristSingular, true);
  closeTo(solution.q[3] + solution.q[5], degToRad(40), 1e-9);
});

test('inverseKinematics reaches a known pose for elbow-up branch', () => {
  const q = [degToRad(25), degToRad(35), degToRad(-45), 0, degToRad(10), 0];
  const target = forwardKinematics(q, DEFAULT_MODEL);
  const solution = inverseKinematics({ x: target.tcp.x, y: target.tcp.y, z: target.tcp.z, phi: target.phi }, DEFAULT_MODEL, 'elbow-up');
  assert.equal(solution.reachable, true);
  const solvedPose = forwardKinematics(solution.q, DEFAULT_MODEL);
  closeTo(solvedPose.tcp.x, target.tcp.x, 1e-6);
  closeTo(solvedPose.tcp.y, target.tcp.y, 1e-6);
  closeTo(solvedPose.tcp.z, target.tcp.z, 1e-6);
  closeTo(solvedPose.phi, target.phi, 1e-9);
});

test('inverseKinematics reports unreachable targets', () => {
  const solution = inverseKinematics({ x: 1000, y: 0, z: 90, phi: 0 }, DEFAULT_MODEL, 'elbow-down');
  assert.equal(solution.reachable, false);
  assert.match(solution.reason, /outside workspace/i);
});

test('PLAYGROUND_PRESETS include named poses with valid joint vectors', () => {
  const ids = PLAYGROUND_PRESETS.map((preset) => preset.id);
  assert.deepEqual(ids, ['zero', 'up', 'side', 'elbow-up', 'pick', 'tilted', 'near-singularity']);
  for (const preset of PLAYGROUND_PRESETS) {
    assert.equal(preset.q.length, 6);
    const pose = forwardKinematics(preset.q, DEFAULT_MODEL);
    assert.equal(Number.isFinite(pose.tcp.x), true);
    assert.equal(Number.isFinite(pose.tcp.y), true);
    assert.equal(Number.isFinite(pose.tcp.z), true);
  }
});

test('explainInverseKinematics returns ordered teachable steps', () => {
  const explanation = explainInverseKinematics({ x: 200, y: 0, z: 90, phi: 0 }, DEFAULT_MODEL, 'elbow-down');
  assert.equal(explanation.solution.reachable, true);
  assert.equal(explanation.steps[0].id, 'wrist-center');
  assert.equal(explanation.steps.at(-1).id, 'tool-roll');
  closeTo(explanation.values.wrist.r, 140);
  closeTo(explanation.values.wrist.z, 0);
  assert.equal(explanation.values.reachability.ok, true);
});

test('calculateTargetError reports Cartesian and orientation error', () => {
  const pose = forwardKinematics([0, 0, 0, 0, 0, 0], DEFAULT_MODEL);
  const error = calculateTargetError(pose, { x: 260, y: 3, z: 94, phi: degToRad(10) });
  closeTo(error.dx, 0);
  closeTo(error.dy, 3);
  closeTo(error.dz, 4);
  closeTo(error.distance, 5);
  closeTo(error.dAngle, Math.acos(Math.cos(degToRad(10)) * Math.cos(Math.atan2(3, 260))), 1e-3);
});

test('findLimitViolations names the joint instead of clamping it', () => {
  const solution = inverseKinematics({ x: 120, y: 0, z: 0, phi: 0 }, DEFAULT_MODEL, 'elbow-down');
  assert.equal(solution.reachable, true);
  const violations = findLimitViolations(solution.q);
  assert.deepEqual(violations.map((item) => item.id), ['theta2', 'theta3']);
  assert.deepEqual(violations.map((item) => item.name), ['плечо', 'локоть']);
});

test('findLimitViolations accepts angles exactly on the limit', () => {
  assert.deepEqual(findLimitViolations(JOINTS.map((joint) => joint.min)), []);
  assert.deepEqual(findLimitViolations(JOINTS.map((joint) => joint.max)), []);
});

test('presets respect joint limits and IK on their branch returns the same angles', () => {
  for (const preset of PLAYGROUND_PRESETS) {
    assert.deepEqual(findLimitViolations(preset.q), [], preset.id);
    const pose = forwardKinematics(preset.q);
    const solution = inverseKinematics({ ...pose.tcp, phi: pose.phi, yaw: pose.yaw, roll: pose.roll }, DEFAULT_MODEL, branchOf(preset.q));
    assert.equal(solution.reachable, true, preset.id);
    solution.q.forEach((angle, index) => closeTo(angle, preset.q[index], 1e-6));
  }
});

test('playground view contains every point the arm can reach', () => {
  const { L1, L2, L3, L4 } = DEFAULT_MODEL;
  const reach = L2 + L3 + L4;
  const inside = ({ x, y }) => x >= 0 && x <= PLAYGROUND_VIEW.width && y >= 0 && y <= PLAYGROUND_VIEW.height;
  for (let deg = 0; deg < 360; deg += 5) {
    const c = reach * Math.cos(degToRad(deg));
    const s = reach * Math.sin(degToRad(deg));
    assert.ok(inside(sidePoint({ r: c, z: L1 + s })), `side view at ${deg} deg`);
    assert.ok(inside(topPoint({ x: c, y: s })), `top view at ${deg} deg`);
  }
});

test('lesson targets stay inside the joint limits', () => {
  const allowed = (target, branch) => {
    const solution = inverseKinematics(target, DEFAULT_MODEL, branch);
    return solution.reachable && findLimitViolations(solution.q).length === 0;
  };
  // inverse-kinematics.html, «проверь себя»: проходят обе ветви
  assert.equal(allowed({ x: 230, y: 0, z: 130, phi: 0 }, 'elbow-up'), true);
  assert.equal(allowed({ x: 230, y: 0, z: 130, phi: 0 }, 'elbow-down'), true);
  // inverse-kinematics.html, пример 7: исходная цель вне лимита локтя, отодвинутая проходит
  assert.equal(allowed({ x: 150, y: 100, z: 100, phi: 0 }, 'elbow-up'), false);
  assert.equal(allowed({ x: 180, y: 100, z: 100, phi: 0 }, 'elbow-up'), true);
  // inverse-kinematics.html, пример 8: инструмент повёрнут вбок
  assert.equal(allowed({ x: 200, y: 0, z: 120, phi: 0, yaw: degToRad(30) }, 'elbow-up'), true);
  // firmware.html: IK 200 0 120 0 0 0
  assert.equal(allowed({ x: 200, y: 0, z: 120, phi: 0 }, 'elbow-up'), true);
});
