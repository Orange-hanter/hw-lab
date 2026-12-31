// Сверяет числа в README и уроках с assets/robot.json.
// Факт: файл, регулярное выражение с одной группой на каждое число и ожидаемые значения.
import robot from '../assets/robot.json' with { type: 'json' };
import { DEFAULT_DYNAMICS, JOINT_TORQUES, gravityTorques } from '../assets/dynamics.mjs';

const { L1, L2, L3, L4 } = robot.linksMm;
const { upperArm, forearm, forearmRoll, wrist, gripper, payloadMax } = robot.massesKg;
const rollOffset = robot.forearmRollOffsetMm;
const links = { L1, L2, L3, L4 };
const reach = L2 + L3 + L4;
const G = gravityTorques([0, 0, 0, 0, 0, 0], payloadMax);
// Худшая поза для θ4: предплечье горизонтально, θ4 = θ5 = 90°.
const rollWorst = Math.abs(gravityTorques([0, 0, 0, Math.PI / 2, Math.PI / 2, 0], payloadMax).G4);
const g = DEFAULT_DYNAMICS.g;
const num = '(-?\\d+(?:\\.\\d+)?)';

const motors = 'docs/mechanics-motors.html';
const dynamics = 'docs/mechanics-dynamics.html';

const passportRows = (file, cells) => Object.entries(links).map(([name, value]) => ({
  file,
  what: `${name}, мм`,
  pattern: new RegExp(`<tr><td>\\$L_${name[1]}\\$</td>${'<td>[^<]*</td>'.repeat(cells)}<td>${num} мм</td>`),
  expected: [value],
}));

const inlineLinks = (file) => ({
  file,
  what: 'L1..L4 в сводке, мм',
  pattern: new RegExp(`\\$L_1 = ${num}\\$ мм[^$]*\\$L_2 = ${num}\\$ мм[^$]*\\$L_3 = ${num}\\$ мм[^$]*\\$L_4 = ${num}\\$ мм`),
  expected: [L1, L2, L3, L4],
});

// Строка таблицы моментов: масса, плечо силы (м), момент (Н·м).
const torqueRow = (section, label, mass, armMm) => ({
  file: motors,
  section,
  what: `${section}: ${label}`,
  pattern: new RegExp(`<td>${label}[^\\n]*?</td>\\s*<td>${num}</td><td>${num}</td><td>${num}</td>`),
  expected: [mass, armMm / 1000, mass * g * armMm / 1000],
});

const torqueTotal = (section, value) => ({
  file: motors,
  section,
  what: `${section}: сумма`,
  pattern: new RegExp(`<th>${num} Н·м</th>`),
  expected: [value],
});

const servoRow = (joint) => ({
  file: 'README.md',
  what: `канал и привод ${joint.id}`,
  pattern: new RegExp(`\\| \\$\\\\theta_${joint.id.at(-1)}\\$ \\|[^|]*\\| CH(\\d), (\\w+) \\|`),
  expected: [joint.channel, joint.servo],
});

const wiringRow = (label, { channel, servo }) => ({
  file: 'docs/parts-3d.html',
  what: `распиновка: ${label}`,
  pattern: new RegExp(`<td>CH(\\d)</td><td>(\\w+)</td><td>${label}`),
  expected: [channel, servo],
});

export const ROBOT_FACTS = [
  inlineLinks('README.md'),
  inlineLinks('docs/index.html'),
  ...Object.entries(links).map(([name, value]) => ({
    file: 'README.md',
    what: `${name} в паспорте, мм`,
    pattern: new RegExp(`\\| \\$L_${name[1]}\\$ \\|[^|]*\\| ${num} мм`),
    expected: [value],
  })),
  ...passportRows('docs/index.html', 1),
  ...passportRows('docs/parts-3d.html', 1),
  ...robot.joints.map(servoRow),
  {
    file: 'README.md',
    what: 'канал и привод схвата',
    pattern: /\| схват \|[^|]*\| CH(\d), (\w+) \|/,
    expected: [robot.gripper.channel, robot.gripper.servo],
  },
  ...robot.joints.map((joint) => wiringRow(`\\$\\\\theta_${joint.id.at(-1)}\\$`, joint)),
  wiringRow('схват', robot.gripper),
  inlineLinks('docs/parts-3d.html'),
  {
    file: 'docs/parts-3d.html',
    what: 'длины печатных сегментов, мм',
    pattern: new RegExp(`Плечевой сегмент</td><td>\\$L_2 = ${num}\\$ мм[\\s\\S]*?Кисть и схват[^\\n]*?\\$L_4 = ${num}\\$ мм`),
    expected: [L2, L4],
  },
  {
    file: 'docs/parts-3d.html',
    what: 'лимиты суставов (все; плечо), градусы',
    pattern: /<td>limits<\/td><td>±(\d+)°, плечо −(\d+)…(\d+)°<\/td>/,
    expected: [robot.joints[0].limitsDeg[1], -robot.joints[1].limitsDeg[0], robot.joints[1].limitsDeg[1]],
  },
  {
    file: 'README.md',
    what: 'груз (г) и вылет (мм)',
    pattern: new RegExp(`до ${num} г на расстоянии ${num} мм`),
    expected: [payloadMax * 1000, reach],
  },
  {
    file: motors,
    what: 'груз (г) и вылет (мм)',
    pattern: new RegExp(`грузоподъёмностью ${num} г на радиусе ${num} мм`),
    expected: [payloadMax * 1000, reach],
  },
  torqueRow('4.2', 'Звено 2', upperArm, L2 / 2),
  torqueRow('4.2', 'Звено 3', forearm, L2 + L3 / 2),
  torqueRow('4.2', 'Серво', forearmRoll, L2 + rollOffset),
  torqueRow('4.2', 'Звено 4', wrist, L2 + L3 + L4 / 2),
  torqueRow('4.2', 'Схват', gripper, reach),
  torqueRow('4.2', 'Полезная нагрузка', payloadMax, reach),
  torqueTotal('4.2', G.G2),
  torqueRow('4.3', 'Звено 3', forearm, L3 / 2),
  torqueRow('4.3', 'Серво', forearmRoll, rollOffset),
  torqueRow('4.3', 'Звено 4', wrist, L3 + L4 / 2),
  torqueRow('4.3', 'Схват', gripper, L3 + L4),
  torqueRow('4.3', 'Груз', payloadMax, L3 + L4),
  torqueTotal('4.3', G.G3),
  torqueRow('4.5', 'Звено 4', wrist, L4 / 2),
  torqueRow('4.5', 'Схват', gripper, L4),
  torqueRow('4.5', 'Груз', payloadMax, L4),
  torqueTotal('4.5', G.G5),
  ...[['2', G.G2], ['3', G.G3], ['4', rollWorst], ['5', G.G5]].map(([joint, value]) => ({
    file: motors,
    what: `итоговая таблица: момент theta_${joint}`,
    pattern: new RegExp(`\\(\\$\\\\theta_${joint}\\$\\)</td>\\s*<td>${num}</td>`),
    expected: [value],
  })),
  {
    file: dynamics,
    what: 'длины в C++, м',
    pattern: new RegExp(`float L2 = ${num}f, L3 = ${num}f, L4 = ${num}f`),
    expected: [L2 / 1000, L3 / 1000, L4 / 1000],
  },
  {
    file: dynamics,
    what: 'массы в C++, кг',
    pattern: new RegExp(`float M2 = ${num}f, M3 = ${num}f, M4 = ${num}f`),
    expected: [upperArm, forearm, wrist],
  },
  {
    file: dynamics,
    what: 'серво θ4 в C++: масса (кг) и вынос (м)',
    pattern: new RegExp(`M_ROLL = ${num}f, D_ROLL = ${num}f`),
    expected: [forearmRoll, rollOffset / 1000],
  },
  { file: dynamics, what: 'масса схвата в C++, кг', pattern: new RegExp(`M_GRIPPER = ${num}f`), expected: [gripper] },
  ...[['2', upperArm], ['3', forearm], ['4', wrist], ['\\\\text\\{сх\\}', gripper], ['\\\\text\\{пов\\}', forearmRoll]].map(([index, value]) => ({
    file: dynamics,
    what: `масса m_${index} в таблице, кг`,
    pattern: new RegExp(`<td>\\$m_${index}\\$</td><td>${num} кг</td>`),
    expected: [value],
  })),
  {
    file: dynamics,
    what: 'A, B, C, кг·м',
    pattern: new RegExp(`\\$A = ${num}\\$ кг·м, \\$B = ${num}\\$ кг·м, \\$C = ${num}\\$ кг·м`),
    expected: [G.leverArms.A, G.leverArms.B, G.leverArms.C],
  },
  ...['G2', 'G3', 'G5'].map((name) => ({
    file: dynamics,
    what: `${name}, Н·м`,
    pattern: new RegExp(`<li>\\$G_${name[1]} = .*\\\\mathbf\\{${num}\\}`),
    expected: [G[name]],
  })),
  ...Object.entries(JOINT_TORQUES).map(([name, value]) => ({
    file: dynamics,
    what: `TAU_${name.toUpperCase()}, Н·м`,
    pattern: new RegExp(`TAU_${name.toUpperCase()}\\s*= ${num}f`),
    expected: [value],
  })),
];

// Часть урока от заголовка «<h3>4.2 » до следующего заголовка.
const sliceSection = (text, section) => {
  const start = text.indexOf(`<h3>${section} `);
  if (start < 0) return '';
  const end = text.slice(start + 1).search(/<h[23]/);
  return end < 0 ? text.slice(start) : text.slice(start, start + 1 + end);
};

// Число в тексте верно, если это ожидаемое значение, округлённое до показанных знаков.
const matches = (shown, expected) => {
  if (typeof expected === 'string') return shown === expected;
  const digits = (shown.split('.')[1] ?? '').length;
  return Math.abs(Number(shown) - expected) <= 0.5 * 10 ** -digits + 1e-9;
};

// readText(file) возвращает содержимое файла по пути от корня репозитория.
export const checkRobotFacts = (readText, facts = ROBOT_FACTS) => facts.flatMap((fact) => {
  const full = readText(fact.file);
  const found = (fact.section ? sliceSection(full, fact.section) : full).match(fact.pattern);
  if (!found) return [`${fact.file}: не найдено «${fact.what}», обновите scripts/robot-facts.mjs`];
  return fact.expected.flatMap((expected, index) => {
    const shown = found[index + 1];
    if (matches(shown, expected)) return [];
    const wanted = typeof expected === 'number' ? Number(expected.toFixed(4)) : expected;
    return [`${fact.file}: «${fact.what}» — в тексте ${shown}, по robot.json ${wanted}`];
  });
});
