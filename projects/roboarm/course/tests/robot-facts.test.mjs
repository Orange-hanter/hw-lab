import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import robot from '../assets/robot.json' with { type: 'json' };
import { ROBOT_FACTS, checkRobotFacts } from '../scripts/robot-facts.mjs';

const readText = (file) => fs.readFileSync(new URL(`../${file}`, import.meta.url), 'utf8');

test('README and lessons agree with robot.json', () => {
  assert.deepEqual(checkRobotFacts(readText), []);
});

test('checkRobotFacts reports a changed number', () => {
  const tampered = (file) => readText(file).replace('на расстоянии 260 мм', 'на расстоянии 290 мм');
  const failures = checkRobotFacts(tampered);
  assert.equal(failures.length, 1);
  assert.match(failures[0], /README\.md.*290.*260/);
});

test('checkRobotFacts fails when the checked text disappears', () => {
  const failures = checkRobotFacts(() => '');
  assert.equal(failures.length, ROBOT_FACTS.length);
});

test('joint limits fit the servo travel with 1500 us at the zero pose', () => {
  for (const joint of robot.joints) {
    const half = robot.servos[joint.servo].travelDeg / 2;
    const [min, max] = joint.limitsDeg;
    assert.ok(min < 0 && max > 0, `${joint.id} must include the zero pose`);
    assert.ok(min >= -half && max <= half, `${joint.id}: ${min}..${max} exceeds +/-${half}`);
  }
});

test('segment lengths live only in robot.json and the L1..L4 notation', () => {
  assert.doesNotMatch(readText('docs/parts-3d.html'), /P_[1-4]|P[₁₂₃₄]/);
});
