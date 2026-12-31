// 3D-модель RoboArm для parts-3d.html и playground.html.
//
// Суставы вложены друг в друга, поэтому поза задаётся теми же углами q, что и в FK.
// Оси сцены: x = x робота, y = z робота (вверх), z = −y робота.
// В каждом звене x идёт вдоль звена, поперечная ось вращения — z.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import robot from './robot.json' with { type: 'json' };

const { L1, L2, L3, L4 } = robot.linksMm;
const HALF_PI = Math.PI / 2;

export const GRIP_MAX = 25; // мм между губками
export const PART_IDS = Object.freeze(['base', 'turret', 'upperArm', 'forearm', 'wrist', 'tool']);

const material = (color, roughness, metalness = 0.05) => new THREE.MeshStandardMaterial({ color, roughness, metalness });

const createMaterials = () => ({
  dark: material(0x33445e, 0.6),
  blue: material(0x4d78c8, 0.5),
  light: material(0xc8d1e3, 0.5),
  grip: material(0xff9b3d, 0.55),
  servo: material(0x272d3a, 0.55, 0.1),
  label: material(0x4a5368, 0.7),
  horn: material(0xe4e7ec, 0.4, 0.2),
  metal: material(0x9aa3b5, 0.25, 0.9),
  rubber: material(0x20242e, 0.95),
  esp: material(0x1b4e7a, 0.5, 0.1),
  pca: material(0x1e6b3c, 0.5, 0.1),
  hole: material(0x0a0d13, 1),
});

/* ---------- Примитивы ---------- */

const add = (group, geometry, mat, position = [0, 0, 0], rotation = [0, 0, 0]) => {
  const mesh = new THREE.Mesh(geometry, mat);
  mesh.position.set(...position);
  mesh.rotation.set(...rotation);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  group.add(mesh);
  return mesh;
};

const box = (group, mat, size, position, rotation) => add(group, new THREE.BoxGeometry(...size), mat, position, rotation);

const ROTATION = { x: [0, 0, HALF_PI], y: [0, 0, 0], z: [HALF_PI, 0, 0] };
const cylinder = (group, mat, axis, radius, height, position, segments = 32) => (
  add(group, new THREE.CylinderGeometry(radius, radius, height, segments), mat, position, ROTATION[axis])
);

// Кольцо с настоящим отверстием вдоль оси.
const ring = (group, mat, axis, outer, inner, height, position) => {
  const shape = new THREE.Shape().absarc(0, 0, outer, 0, 2 * Math.PI, false);
  shape.holes.push(new THREE.Path().absarc(0, 0, inner, 0, 2 * Math.PI, true));
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: height, bevelEnabled: false, curveSegments: 28 });
  geometry.translate(0, 0, -height / 2);
  const rotation = { x: [0, HALF_PI, 0], y: [HALF_PI, 0, 0], z: [0, 0, 0] }[axis];
  return add(group, geometry, mat, position, rotation);
};

const roundedRect = (width, height, radius) => {
  const w = width / 2;
  const h = height / 2;
  const shape = new THREE.Shape();
  shape.moveTo(-w + radius, -h);
  shape.lineTo(w - radius, -h);
  shape.absarc(w - radius, -h + radius, radius, -HALF_PI, 0, false);
  shape.lineTo(w, h - radius);
  shape.absarc(w - radius, h - radius, radius, 0, HALF_PI, false);
  shape.lineTo(-w + radius, h);
  shape.absarc(-w + radius, h - radius, radius, HALF_PI, Math.PI, false);
  shape.lineTo(-w, -h + radius);
  shape.absarc(-w + radius, -h + radius, radius, Math.PI, 1.5 * Math.PI, false);
  return shape;
};

// Щека звена в плоскости xy: два скруглённых конца, отверстия под валы и облегчающие окна.
const cheekShape = (length, r0, r1, bore, windows = []) => {
  const lean = Math.asin((r0 - r1) / length);
  const shape = new THREE.Shape();
  shape.absarc(0, 0, r0, HALF_PI - lean, 1.5 * Math.PI + lean, false);
  shape.absarc(length, 0, r1, -HALF_PI + lean, HALF_PI - lean, false);
  shape.closePath();
  for (const x of [0, length]) shape.holes.push(new THREE.Path().absarc(x, 0, bore, 0, 2 * Math.PI, true));
  for (const [from, to, half] of windows) {
    const hole = new THREE.Path();
    hole.absarc(to - half, 0, half, -HALF_PI, HALF_PI, false);
    hole.absarc(from + half, 0, half, HALF_PI, 1.5 * Math.PI, false);
    hole.closePath();
    shape.holes.push(hole);
  }
  return shape;
};

const plate = (group, mat, shape, thickness, position, rotation) => {
  const geometry = new THREE.ExtrudeGeometry(shape, {
    depth: thickness - 1, bevelEnabled: true, bevelThickness: 0.5, bevelSize: 0.5, bevelSegments: 2, curveSegments: 24,
  });
  geometry.translate(0, 0, -(thickness - 1) / 2);
  return add(group, geometry, mat, position, rotation);
};

// Серво: вал в начале координат смотрит вдоль +z, корпус уходит в −z, длинная сторона — вдоль −x.
const servo = (M, size = 'standard') => {
  const s = size === 'micro'
    ? { length: 23, width: 12, height: 23, shaft: 6, ear: 32, horn: 5.5 }
    : { length: 40, width: 20, height: 38, shaft: 10, ear: 46, horn: 10 };
  const g = new THREE.Group();
  const cx = -(s.length / 2 - s.shaft);
  const body = new THREE.ExtrudeGeometry(roundedRect(s.length, s.width, 1.5), { depth: s.height, bevelEnabled: false });
  body.translate(cx, 0, -s.height);
  add(g, body, M.servo);
  box(g, M.servo, [s.ear, s.width, 2.5], [cx, 0, -s.height * 0.27]);
  box(g, M.label, [s.length * 0.7, 0.4, s.height * 0.4], [cx, s.width / 2, -s.height * 0.62]);
  cylinder(g, M.servo, 'z', s.width * 0.42, 1.6, [0, 0, 0.8]);
  cylinder(g, M.metal, 'z', s.width * 0.14, 5, [0, 0, 2.5], 16);
  cylinder(g, M.horn, 'z', s.horn, 2, [0, 0, 3.4]);
  return g;
};

const placeServo = (group, M, size, position, rotation) => {
  const g = servo(M, size);
  g.position.set(...position);
  g.rotation.set(...rotation);
  group.add(g);
};

const bearing = (group, M, axis, position, [outer, inner, width] = [11, 4, 7]) => {
  const wall = (outer - inner) / 4;
  ring(group, M.metal, axis, outer, outer - wall, width, position);
  ring(group, M.metal, axis, inner + wall, inner, width, position);
  ring(group, M.rubber, axis, outer - wall, inner + wall, width * 0.8, position);
};

const screws = (group, M, axis, radius, count, position) => {
  for (let i = 0; i < count; i += 1) {
    const a = (i + 0.5) * 2 * Math.PI / count;
    const u = radius * Math.cos(a);
    const v = radius * Math.sin(a);
    const offset = { x: [0, u, v], y: [u, 0, v], z: [u, v, 0] }[axis];
    cylinder(group, M.metal, axis, 1.5, 1.6, position.map((value, k) => value + offset[k]), 12);
  }
};

/* ---------- Детали ---------- */

const buildBase = (M) => {
  const g = new THREE.Group();
  const wall = roundedRect(100, 100, 12);
  wall.holes.push(new THREE.Path(roundedRect(92, 92, 9).getPoints(8)));
  const walls = new THREE.ExtrudeGeometry(wall, { depth: 42, bevelEnabled: false, curveSegments: 10 });
  add(g, walls, M.dark, [0, 5, 0], [-HALF_PI, 0, 0]);
  plate(g, M.dark, roundedRect(100, 100, 12), 4, [0, 3, 0], [-HALF_PI, 0, 0]);
  plate(g, M.dark, roundedRect(100, 100, 12), 4, [0, 48, 0], [-HALF_PI, 0, 0]);
  // Вентиляция и ввод питания
  for (let i = 0; i < 6; i += 1) box(g, M.hole, [3, 20, 0.6], [-20 + i * 8, 26, 50.1]);
  cylinder(g, M.hole, 'x', 4, 0.8, [-50.1, 18, 20]);
  box(g, M.esp, [0.8, 14, 26], [-50.1, 30, -16]);
  // Гнездо под подшипник базы
  ring(g, M.dark, 'y', 24, 11, 7, [0, 53, 0]);
  bearing(g, M, 'y', [0, 54, 0]);
  screws(g, M, 'y', 36, 4, [0, 50.4, 0]);
  for (const [x, z] of [[-38, -38], [38, -38], [-38, 38], [38, 38]]) cylinder(g, M.rubber, 'y', 6, 2, [x, 1, z], 20);
  return g;
};

// Начало координат — на полу под осью базы. Серво плеча стоит между щёк, вал — на высоте L1.
const buildTurret = (M) => {
  const g = new THREE.Group();
  cylinder(g, M.blue, 'y', 32, 5, [0, 60, 0], 48);
  cylinder(g, M.metal, 'y', 4, 12, [0, 55, 0], 20);
  const cheek = new THREE.Shape();
  cheek.moveTo(-20, 0);
  cheek.lineTo(20, 0);
  cheek.lineTo(14, L1 - 62);
  cheek.absarc(0, L1 - 62, 14, 0, Math.PI, false);
  cheek.closePath();
  cheek.holes.push(new THREE.Path().absarc(0, L1 - 62, 11, 0, 2 * Math.PI, true));
  for (const z of [-25, 25]) plate(g, M.blue, cheek, 4, [0, 62, z]);
  bearing(g, M, 'z', [0, L1, -25.5], [11, 4, 7]);
  cylinder(g, M.metal, 'z', 4, 14, [0, L1, -29], 20);
  // Вал DS3235 вверху, корпус уходит вниз к диску
  placeServo(g, M, 'standard', [0, L1, 20], [0, 0, HALF_PI]);
  return g;
};

// Начало — ось плеча.
const buildUpperArm = (M) => {
  const g = new THREE.Group();
  const shape = cheekShape(L2, 16, 14, 4, [[24, L2 - 20, 6]]);
  for (const z of [-32, 32]) plate(g, M.blue, shape, 4, [0, 0, z]);
  // Перемычка и гнездо серво локтя
  box(g, M.blue, [4, 22, 60], [L2 - 38, 0, 0]);
  box(g, M.blue, [22, 4, 60], [L2 - 50, -9, 0]);
  placeServo(g, M, 'standard', [L2, 0, 20], [0, 0, 0]);
  cylinder(g, M.horn, 'z', 10, 2, [0, 0, 29], 28);
  screws(g, M, 'z', 7, 4, [0, 0, 34]);
  ring(g, M.metal, 'z', 7, 4, 2, [0, 0, -35]);
  cylinder(g, M.metal, 'z', 4, 14, [L2, 0, -29], 20);
  return g;
};

// Начало — ось локтя. Вилка, корпус серво θ4 вдоль звена и подшипник поворотной части.
const buildForearm = (M) => {
  const g = new THREE.Group();
  for (const z of [-26, 26]) {
    const lug = cheekShape(18, 13, 12, 4);
    lug.holes.pop();
    plate(g, M.light, lug, 4, [0, 0, z]);
  }
  bearing(g, M, 'z', [0, 0, -26], [11, 4, 5]);
  screws(g, M, 'z', 7, 4, [0, 0, 28.6]);
  box(g, M.light, [3, 24, 56], [18.5, 0, 0]);
  // Лоток вокруг серво: снизу и по бокам, сверху корпус открыт
  box(g, M.light, [40, 3, 28], [41, -13, 0]);
  for (const z of [-12.5, 12.5]) box(g, M.light, [40, 26, 3], [41, 0, z]);
  placeServo(g, M, 'standard', [57, 0, 0], [0, HALF_PI, -HALF_PI]);
  ring(g, M.light, 'x', 21, 16, 9, [61, 0, 0]);
  bearing(g, M, 'x', [61.5, 0, 0], [16, 10, 7]);
  return g;
};

// Начало — ось локтя (поворот вокруг x). Держит серво θ5, вал — в точке x = L3.
const buildWristCarrier = (M) => {
  const g = new THREE.Group();
  cylinder(g, M.blue, 'x', 9.6, 8, [61.5, 0, 0]);
  cylinder(g, M.blue, 'x', 20, 3, [67, 0, 0], 40);
  for (const y of [-11.5, 11.5]) box(g, M.blue, [30, 3, 24], [82, y, -8]);
  placeServo(g, M, 'standard', [L3, 0, 20], [0, 0, 0]);
  cylinder(g, M.metal, 'z', 4, 10, [L3, 0, -23], 20);
  return g;
};

// Начало — ось наклона кисти. Серво θ6 вдоль инструмента, дальше схват; TCP при x = L4.
const buildTool = (M) => {
  const g = new THREE.Group();
  const lug = cheekShape(16, 12, 11, 4);
  lug.holes.pop();
  for (const z of [-26, 26]) plate(g, M.light, lug, 3, [0, 0, z]);
  screws(g, M, 'z', 7, 4, [0, 0, 28]);
  box(g, M.light, [3, 22, 55], [16.5, 0, 0]);
  for (const z of [-8, 8]) box(g, M.light, [18, 14, 2.5], [27, 0, z]);
  placeServo(g, M, 'micro', [41, 0, 0], [0, HALF_PI, -HALF_PI]);

  // Поворотная часть: θ6 вращает её вокруг x
  const spin = new THREE.Group();
  g.add(spin);
  box(spin, M.blue, [3, 20, 44], [46.5, 0, 0]);
  cylinder(spin, M.metal, 'z', 1.6, 42, [50.5, -5, 0], 14);
  box(spin, M.blue, [14, 3, 26], [54, 10, 0]);
  placeServo(spin, M, 'micro', [54, 13, 5.5], [HALF_PI, 0, HALF_PI]);

  const jaws = [1, -1].map((side) => {
    const jaw = new THREE.Group();
    box(jaw, M.grip, [7, 13, 5], [50.5, -3, side * 4]);
    box(jaw, M.grip, [16, 10, 3.5], [L4 - 2, 0, side * 3.3]);
    box(jaw, M.rubber, [11, 8, 1.5], [L4 + 0.5, 0, side * 0.8]);
    spin.add(jaw);
    return { jaw, side };
  });
  const tcp = new THREE.Object3D();
  tcp.position.x = L4;
  spin.add(tcp);
  return { group: g, spin, tcp, setGrip: (gap) => jaws.forEach(({ jaw, side }) => { jaw.position.z = side * gap / 2; }) };
};

/* ---------- Сборка ---------- */

const AXIS_COLORS = [0x6ea8ff, 0x7ce0a5, 0x7ce0a5, 0xffb86b, 0xc47ce0, 0xffb86b];

const axisLine = (direction, length, color) => {
  const points = [direction.clone().multiplyScalar(-length), direction.clone().multiplyScalar(length)];
  const line = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineBasicMaterial({ color, depthTest: false, transparent: true, opacity: 0.9 }),
  );
  line.renderOrder = 10;
  return line;
};

export const createArm = () => {
  const root = new THREE.Group();
  const joint = (parent) => {
    const group = new THREE.Group();
    parent.add(group);
    return group;
  };
  const base = joint(root);
  const turret = joint(root);          // θ1, вокруг вертикали
  const shoulder = joint(turret);      // θ2
  const elbow = joint(shoulder);       // θ3
  const forearmRoll = joint(elbow);    // θ4, вокруг предплечья
  const wrist = joint(forearmRoll);    // θ5
  const X = new THREE.Vector3(1, 0, 0);
  const Y = new THREE.Vector3(0, 1, 0);
  const Z = new THREE.Vector3(0, 0, 1);

  // У каждой детали свои материалы, чтобы подсветка не задевала соседей.
  const parts = new Map();
  const mount = (id, parent, build) => {
    const built = build(createMaterials());
    const group = built.group ?? built;
    group.traverse((object) => { if (object.isMesh) object.userData.partId = id; });
    parent.add(group);
    parts.set(id, group);
    return built;
  };
  mount('base', base, buildBase);
  mount('turret', turret, buildTurret);
  mount('upperArm', shoulder, buildUpperArm);
  mount('forearm', elbow, buildForearm);
  mount('wrist', forearmRoll, buildWristCarrier);
  const tool = mount('tool', wrist, buildTool);

  const axes = [
    [turret, Y, 150], [shoulder, Z, 60], [elbow, Z, 60], [forearmRoll, X, 130], [wrist, Z, 50], [wrist, X, 90],
  ].map(([parent, direction, length], index) => {
    const line = axisLine(direction, length, AXIS_COLORS[index]);
    line.visible = false;
    parent.add(line);
    return line;
  });

  // explode: 0 — собрано, 1 — детали раздвинуты вдоль цепи
  const setPose = (q, { grip = GRIP_MAX, explode = 0 } = {}) => {
    turret.position.y = 45 * explode;
    turret.rotation.y = q[0];
    shoulder.position.set(0, L1 + 60 * explode, 0);
    shoulder.rotation.z = q[1];
    elbow.position.x = L2 + 45 * explode;
    elbow.rotation.z = q[2];
    forearmRoll.position.x = 45 * explode;
    forearmRoll.rotation.x = q[3];
    wrist.position.x = L3 + 50 * explode;
    wrist.rotation.z = q[4];
    tool.spin.rotation.x = q[5];
    tool.setGrip(grip);
  };
  setPose([0, 0, 0, 0, 0, 0]);

  // Положение TCP в координатах робота, мм.
  const tcpPosition = () => {
    root.updateWorldMatrix(true, true);
    const p = root.worldToLocal(tool.tcp.getWorldPosition(new THREE.Vector3()));
    return { x: p.x, y: -p.z, z: p.y };
  };

  const setHighlight = (id, on) => {
    parts.get(id)?.traverse((object) => {
      if (!object.isMesh) return;
      object.material.emissive.setHex(on ? 0x2a5cff : 0x000000);
      object.material.emissiveIntensity = on ? 0.4 : 1;
    });
  };

  return {
    root,
    parts,
    setPose,
    setHighlight,
    tcpPosition,
    showAxes: (visible) => axes.forEach((line) => { line.visible = visible; }),
  };
};

// Цель IK: точка и стрелка вдоль инструмента. R — матрица ориентации в осях робота.
export const createTargetMarker = () => {
  const group = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({ color: 0xff7a7a, transparent: true, opacity: 0.85 });
  const point = new THREE.Mesh(new THREE.SphereGeometry(4.5, 20, 14), mat);
  const stick = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 38, 10), mat);
  stick.rotation.z = HALF_PI;
  stick.position.x = -23;
  const side = new THREE.Mesh(new THREE.CylinderGeometry(0.9, 0.9, 26, 10), mat);
  side.rotation.x = HALF_PI;
  side.position.x = -42;
  group.add(point, stick, side);
  return {
    object: group,
    set: ({ x, y, z }, R) => {
      group.position.set(x, z, -y);
      const column = (i) => new THREE.Vector3(R[0][i], R[2][i], -R[1][i]);
      const matrix = new THREE.Matrix4().makeBasis(column(0), column(2), column(1).negate());
      group.quaternion.setFromRotationMatrix(matrix);
    },
  };
};

/* ---------- Сцена ---------- */

export const createStage = (container, { camera: cameraPosition, target, onFrame } = {}) => {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0d1119);
  scene.fog = new THREE.Fog(0x0d1119, 1000, 2000);
  const camera = new THREE.PerspectiveCamera(34, 1, 1, 4000);
  camera.position.set(...(cameraPosition ?? [420, 330, 520]));

  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  container.appendChild(renderer.domElement);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(...(target ?? [90, 120, 0]));
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.minDistance = 120;
  controls.maxDistance = 1500;
  controls.maxPolarAngle = Math.PI * 0.52;

  scene.add(new THREE.HemisphereLight(0xcfdcf5, 0x1b2230, 1.5));
  const sun = new THREE.DirectionalLight(0xfff2dc, 2.6);
  sun.position.set(240, 460, 280);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -420, right: 420, top: 480, bottom: -320, near: 50, far: 1200 });
  sun.shadow.bias = -0.0006;
  sun.shadow.normalBias = 0.6;
  scene.add(sun);
  const fill = new THREE.DirectionalLight(0x8fb6ff, 0.9);
  fill.position.set(-260, 160, -240);
  scene.add(fill);

  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(700, 64),
    new THREE.MeshStandardMaterial({ color: 0x161c28, roughness: 0.95 }),
  );
  ground.rotation.x = -HALF_PI;
  ground.receiveShadow = true;
  scene.add(ground);
  const grid = new THREE.GridHelper(800, 16, 0x3a465c, 0x232c3b); // клетка 50 мм
  grid.position.y = 0.4;
  scene.add(grid);

  const resize = () => {
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (!width || !height) return;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
  };
  new ResizeObserver(resize).observe(container);
  resize();

  let last = performance.now();
  renderer.setAnimationLoop(() => {
    const now = performance.now();
    onFrame?.(Math.min(0.05, (now - last) / 1000));
    last = now;
    controls.update();
    renderer.render(scene, camera);
  });
  return { scene, camera, controls, renderer };
};
