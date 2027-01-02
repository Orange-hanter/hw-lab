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
  radToDeg,
  sidePoint,
  topPoint,
  toolRotation,
  wristCenterFromTcp,
} from './playground-kinematics.mjs';

const jointInputs = [...document.querySelectorAll('[data-joint]')];
const jointOutputs = [...document.querySelectorAll('[data-output]')];
const svg = document.getElementById('playground-svg');
const tcpReadout = document.getElementById('tcp-readout');
const orientationReadout = document.getElementById('orientation-readout');
const wristReadout = document.getElementById('wrist-readout');
const errorReadout = document.getElementById('error-readout');
const solutionReadout = document.getElementById('solution-readout');
const status = document.getElementById('ik-status');
const solveButton = document.getElementById('solve-ik');
const applyButton = document.getElementById('apply-solution');
const resetButton = document.getElementById('reset-playground');
const presetButtons = document.getElementById('preset-buttons');
const ikSteps = document.getElementById('ik-steps');

const targetX = document.getElementById('target-x');
const targetY = document.getElementById('target-y');
const targetZ = document.getElementById('target-z');
const targetPhi = document.getElementById('target-phi');
const targetYaw = document.getElementById('target-yaw');
const targetRoll = document.getElementById('target-roll');
const targetBranch = document.getElementById('target-branch');

const gripInput = document.getElementById('grip');
const gripOutput = document.getElementById('grip-output');
const stage3d = document.getElementById('playground-3d');
const stageMessage = document.getElementById('playground-3d-message');
const axesButton = document.getElementById('toggle-axes');

const BRANCH_LABELS = { 'elbow-up': 'локоть вверх', 'elbow-down': 'локоть вниз' };

let lastSolution = null;
// Точные углы позы. Слайдеры показывают их с округлением до градуса.
let currentQ = [...PLAYGROUND_PRESETS[0].q];
// 3D-сцена подгружается отдельно: без WebGL или сети остаётся плоская схема.
let view3d = null;

const formatMm = (value) => `${value.toFixed(1)} мм`;
const formatDeg = (value) => `${Math.round(value)}°`;
const formatPreciseDeg = (radians) => `${radToDeg(radians).toFixed(1)}°`;

const readTarget = () => ({
  x: Number(targetX.value),
  y: Number(targetY.value),
  z: Number(targetZ.value),
  phi: degToRad(Number(targetPhi.value)),
  yaw: degToRad(Number(targetYaw.value)),
  roll: degToRad(Number(targetRoll.value)),
});

const setAngles = (q) => {
  currentQ = [...q];
  q.forEach((angle, index) => {
    jointInputs[index].value = String(Math.round(radToDeg(angle)));
  });
  render();
};

const describeViolation = ({ name, angle, min, max }) => (
  `${name} ${formatPreciseDeg(angle)} (допустимо ${formatDeg(radToDeg(min))}…${formatDeg(radToDeg(max))})`
);

const line = (a, b, className = 'playground-link') => `<line class="${className}" x1="${a.x}" y1="${a.y}" x2="${b.x}" y2="${b.y}"/>`;
const dot = (p, className, label) => `
  <circle class="${className}" cx="${p.x}" cy="${p.y}" r="6"/>
  <text class="playground-label" x="${p.x + 8}" y="${p.y - 8}">${label}</text>`;

const draw = (pose) => {
  const shoulder = sidePoint(pose.planar.shoulder);
  const elbow = sidePoint(pose.planar.elbow);
  const wrist = sidePoint(pose.planar.wrist);
  const tcp = sidePoint(pose.planar.tcp);
  const topBase = topPoint({ x: 0, y: 0 });
  const topTcp = topPoint(pose.tcp);
  const topElbow = topPoint(pose.elbow);
  const topWrist = topPoint(pose.wrist);
  const targetValues = readTarget();
  const target = topPoint(targetValues);
  const targetWristCenter = wristCenterFromTcp(targetValues);
  const theta1 = targetWristCenter.r < 1e-6 ? 0 : Math.atan2(targetWristCenter.y, targetWristCenter.x);
  const targetWrist = sidePoint({ r: targetWristCenter.r, z: targetWristCenter.worldZ });
  const targetTcp = sidePoint({
    r: targetValues.x * Math.cos(theta1) + targetValues.y * Math.sin(theta1),
    z: targetValues.z,
  });
  const topTargetWrist = topPoint(targetWristCenter);

  const { side, top, width, height } = PLAYGROUND_VIEW;
  const topReach = (DEFAULT_MODEL.L2 + DEFAULT_MODEL.L3 + DEFAULT_MODEL.L4) * top.scale;

  svg.innerHTML = `
    <defs>
      <marker id="playground-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
        <path d="M 0 0 L 8 4 L 0 8 z" fill="#7ce0a5"/>
      </marker>
    </defs>
    <text class="playground-title" x="30" y="30">Плоскость плеча</text>
    <line class="playground-grid" x1="25" y1="${side.y}" x2="475" y2="${side.y}"/>
    <line class="playground-grid" x1="${side.x}" y1="40" x2="${side.x}" y2="${height - 10}"/>
    <text class="playground-label" x="25" y="${side.y + 15}">z = 0</text>
    <circle class="playground-wrist-workspace" cx="${shoulder.x}" cy="${shoulder.y}" r="${(DEFAULT_MODEL.L2 + DEFAULT_MODEL.L3) * side.scale}"/>
    <circle class="playground-wrist-workspace inner" cx="${shoulder.x}" cy="${shoulder.y}" r="${Math.abs(DEFAULT_MODEL.L2 - DEFAULT_MODEL.L3) * side.scale}"/>
    ${line(shoulder, elbow)}
    ${line(elbow, wrist)}
    ${line(wrist, tcp, 'playground-link wrist')}
    ${dot(shoulder, 'playground-joint', 'плечо')}
    ${dot(elbow, 'playground-joint elbow', 'локоть')}
    ${dot(wrist, 'playground-joint wrist', 'кисть')}
    ${dot(tcp, 'playground-tcp', 'TCP')}
    ${dot(targetWrist, 'playground-wrist-target', '')}
    <line class="playground-approach" x1="${wrist.x}" y1="${wrist.y}" x2="${tcp.x}" y2="${tcp.y}" marker-end="url(#playground-arrow)"/>
    <line class="playground-target-line" x1="${targetWrist.x}" y1="${targetWrist.y}" x2="${targetTcp.x}" y2="${targetTcp.y}"/>
    <circle class="playground-target" cx="${targetTcp.x}" cy="${targetTcp.y}" r="7"/>

    <text class="playground-title" x="510" y="30">Вид сверху</text>
    <circle class="playground-workspace" cx="${top.x}" cy="${top.y}" r="${topReach}"/>
    <line class="playground-grid" x1="${top.x - topReach - 10}" y1="${top.y}" x2="${width - 10}" y2="${top.y}"/>
    <line class="playground-grid" x1="${top.x}" y1="${top.y - topReach - 10}" x2="${top.x}" y2="${top.y + topReach + 10}"/>
    ${line(topBase, topElbow, 'playground-link top')}
    ${line(topElbow, topWrist, 'playground-link top')}
    ${line(topWrist, topTcp, 'playground-link top wrist')}
    ${dot(topBase, 'playground-joint', 'база')}
    ${dot(topTcp, 'playground-tcp', 'TCP')}
    ${dot(topTargetWrist, 'playground-wrist-target', '')}
    <circle class="playground-target" cx="${target.x}" cy="${target.y}" r="7"/>
    <text class="playground-label target" x="${target.x + 9}" y="${target.y + 20}">цель</text>
  `;
};

const formatStepValue = (step) => {
  if (step.value === null) return 'нет значения: цель вне рабочего кольца';
  if (step.id === 'wrist-center') {
    const { x, y, worldZ, r, z } = step.value;
    return `(${x.toFixed(1)}, ${y.toFixed(1)}, ${worldZ.toFixed(1)}) мм; r_w=${formatMm(r)}, z'_w=${formatMm(z)}`;
  }
  if (step.id === 'reachability') return `D=${formatMm(step.value)}`;
  if (step.unit === 'rad') return formatPreciseDeg(step.value);
  if (step.unit === 'mm') return formatMm(step.value);
  return String(step.value);
};

const renderIkSteps = (explanation) => {
  const reach = explanation.values.reachability;
  ikSteps.innerHTML = explanation.steps.map((step) => `
    <li class="${step.id === 'reachability' && !reach.ok ? 'warn' : ''}">
      <strong>${step.title}</strong>
      <code>${step.formula}</code>
      <span>${formatStepValue(step)}</span>
    </li>
  `).join('');
};

const updateReadout = (pose) => {
  jointOutputs.forEach((output, index) => {
    output.textContent = formatDeg(radToDeg(currentQ[index]));
  });
  gripOutput.textContent = `${gripInput.value} мм`;
  tcpReadout.textContent = `x=${formatMm(pose.tcp.x)}, y=${formatMm(pose.tcp.y)}, z=${formatMm(pose.tcp.z)}`;
  orientationReadout.textContent = [pose.phi, pose.yaw, pose.roll].map((angle) => formatDeg(radToDeg(angle))).join(' / ');
  wristReadout.textContent = `r=${formatMm(pose.planar.wrist.r)}, z=${formatMm(pose.planar.wrist.z - DEFAULT_MODEL.L1)}`;
  const error = calculateTargetError(pose, readTarget());
  errorReadout.textContent = `|e|=${formatMm(error.distance)}, поворот ${formatPreciseDeg(error.dAngle)}`;
  errorReadout.className = error.distance < 0.5 && error.dAngle < degToRad(0.5) ? 'ok' : 'warn';
};

function render() {
  const pose = forwardKinematics(currentQ, DEFAULT_MODEL);
  draw(pose);
  updateReadout(pose);
  view3d?.update();
}

const solveIk = () => {
  const target = readTarget();
  const explanation = explainInverseKinematics(target, DEFAULT_MODEL, targetBranch.value);
  renderIkSteps(explanation);
  lastSolution = explanation.solution;

  if (!lastSolution.reachable) {
    applyButton.disabled = true;
    status.textContent = `Цель недостижима: ${lastSolution.reason}.`;
    status.className = 'playground-status warn';
    solutionReadout.textContent = 'нет решения';
    render();
    return;
  }

  solutionReadout.textContent = lastSolution.q.map((angle) => formatDeg(radToDeg(angle))).join(', ');

  const violations = findLimitViolations(lastSolution.q);
  if (violations.length > 0) {
    const otherBranch = targetBranch.value === 'elbow-up' ? 'elbow-down' : 'elbow-up';
    const other = inverseKinematics(target, DEFAULT_MODEL, otherBranch);
    const hint = other.reachable && findLimitViolations(other.q).length === 0
      ? `Ветвь «${BRANCH_LABELS[otherBranch]}» проходит по лимитам.`
      : 'Другая ветвь тоже не проходит: измените точку или ориентацию.';
    applyButton.disabled = true;
    status.textContent = `Геометрически цель достижима, но углы вне лимитов: ${violations.map(describeViolation).join(', ')}. ${hint}`;
    status.className = 'playground-status warn';
    render();
    return;
  }

  applyButton.disabled = false;
  const singularNote = lastSolution.wristSingular
    ? ' Кисть выпрямлена (θ₅ = 0): определена только сумма θ₄ + θ₆, показан вариант с θ₄ = 0.'
    : '';
  status.textContent = `IK нашла решение. Нажмите «Применить углы», чтобы перевести слайдеры в найденную позу.${singularNote}`;
  status.className = 'playground-status ok';
  render();
};

const setTargetFromPose = (pose) => {
  const toInput = (value) => String(Number(value.toFixed(1)));
  targetX.value = toInput(pose.tcp.x);
  targetY.value = toInput(pose.tcp.y);
  targetZ.value = toInput(pose.tcp.z);
  targetPhi.value = toInput(radToDeg(pose.phi));
  targetYaw.value = toInput(radToDeg(pose.yaw));
  targetRoll.value = toInput(radToDeg(pose.roll));
};

const createPresetButtons = () => {
  presetButtons.innerHTML = PLAYGROUND_PRESETS.map((preset) => (
    `<button type="button" data-preset="${preset.id}">${preset.label}</button>`
  )).join('');
  presetButtons.addEventListener('click', (event) => {
    const button = event.target.closest('[data-preset]');
    if (!button) return;
    const preset = PLAYGROUND_PRESETS.find((item) => item.id === button.dataset.preset);
    if (!preset) return;
    const pose = forwardKinematics(preset.q, DEFAULT_MODEL);
    setAngles(preset.q);
    setTargetFromPose(pose);
    targetBranch.value = branchOf(preset.q);
    solutionReadout.textContent = 'нет решения';
    applyButton.disabled = true;
    lastSolution = null;
    status.textContent = `Поза «${preset.label}» применена. Нажмите «Решить IK», чтобы разобрать её обратно в углы.`;
    status.className = 'playground-status ok';
    render();
  });
};

jointInputs.forEach((input, index) => {
  input.min = String(Math.round(radToDeg(JOINTS[index].min)));
  input.max = String(Math.round(radToDeg(JOINTS[index].max)));
  input.addEventListener('input', () => {
    currentQ[index] = degToRad(Number(input.value));
    render();
  });
});
[targetX, targetY, targetZ, targetPhi, targetYaw, targetRoll, targetBranch].forEach((input) => input.addEventListener('input', () => {
  applyButton.disabled = true;
  status.textContent = 'Цель изменена. Нажмите «Решить IK», чтобы пересчитать углы.';
  status.className = 'playground-status';
  ikSteps.innerHTML = '<li>Нажмите «Решить IK», чтобы увидеть расчёт по шагам.</li>';
  render();
}));
solveButton.addEventListener('click', solveIk);
applyButton.addEventListener('click', () => {
  if (!lastSolution?.reachable) return;
  setAngles(lastSolution.q);
});
resetButton.addEventListener('click', () => {
  setAngles(PLAYGROUND_PRESETS[0].q);
  setTargetFromPose(forwardKinematics(currentQ));
  gripInput.value = gripInput.max;
  targetBranch.value = 'elbow-up';
  lastSolution = null;
  applyButton.disabled = true;
  solutionReadout.textContent = 'нет решения';
  status.textContent = 'Задайте цель и нажмите «Решить IK».';
  status.className = 'playground-status';
  ikSteps.innerHTML = '<li>Нажмите «Решить IK», чтобы увидеть расчёт по шагам.</li>';
  render();
});

gripInput.addEventListener('input', render);

const start3d = async () => {
  try {
    const { createArm, createStage, createTargetMarker } = await import('./arm-3d.mjs');
    const arm = createArm();
    const marker = createTargetMarker();
    // Показанная поза догоняет заданную, чтобы переход между решениями был виден.
    const shown = [...currentQ];
    let settled = false;
    const { scene } = createStage(stage3d, {
      camera: [380, 330, 520],
      target: [90, 110, 0],
      onFrame: (dt) => {
        if (settled) return;
        const k = 1 - Math.exp(-10 * dt);
        settled = true;
        currentQ.forEach((angle, index) => {
          const rest = angle - shown[index];
          if (Math.abs(rest) < 1e-4) {
            shown[index] = angle;
          } else {
            shown[index] += rest * k;
            settled = false;
          }
        });
        arm.setPose(shown, { grip: Number(gripInput.value) });
      },
    });
    scene.add(arm.root, marker.object);
    view3d = {
      arm,
      update: () => {
        settled = false;
        const target = readTarget();
        marker.set(target, toolRotation(target));
      },
    };
    axesButton.addEventListener('click', () => {
      const visible = axesButton.getAttribute('aria-pressed') !== 'true';
      axesButton.setAttribute('aria-pressed', String(visible));
      arm.showAxes(visible);
    });
    stageMessage.remove();
    view3d.update();
  } catch (error) {
    axesButton.disabled = true;
    stageMessage.textContent = `3D-сцена не загрузилась (${error.message}). Плоская схема ниже работает без неё.`;
  }
};

svg.setAttribute('viewBox', `0 0 ${PLAYGROUND_VIEW.width} ${PLAYGROUND_VIEW.height}`);
createPresetButtons();
setAngles(currentQ);
start3d();
