import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { checkRobotFacts } from './robot-facts.mjs';

const root = process.cwd();
const docsDir = path.join(root, 'docs');
const assetsDir = path.join(root, 'assets');
const controlCharPattern = /[\x00-\x08\x0B\x0C\x0E-\x1F]/u;

const existingFiles = (dir, predicate) => {
  if (!fs.existsSync(dir)) return [];
  return fs.readdirSync(dir)
    .filter(predicate)
    .map((file) => path.join(dir, file));
};

const toRelative = (file) => path.relative(root, file).split(path.sep).join('/');

const markdownFiles = [path.join(root, 'README.md'), path.join(root, '../firmware/README.md')].filter((file) => fs.existsSync(file));
const htmlFiles = existingFiles(docsDir, (file) => file.endsWith('.html'));
const jsFiles = existingFiles(assetsDir, (file) => file.endsWith('.js') || file.endsWith('.mjs'));
const scannedFiles = [...markdownFiles, ...htmlFiles, ...jsFiles];
const allowedIconColors = new Set(['orange', 'green', 'purple']);

let failures = [];

for (const file of scannedFiles) {
  const text = fs.readFileSync(file, 'utf8');
  const lines = text.split(/\n/);
  lines.forEach((line, index) => {
    if (controlCharPattern.test(line)) {
      failures.push(`${toRelative(file)}:${index + 1}: stray control character`);
    }
  });
}

if (failures.length === 0) {
  console.log('No stray control characters found.');
}

const anchors = new Map();
for (const file of htmlFiles) {
  const text = fs.readFileSync(file, 'utf8');
  const set = new Set();
  for (const match of text.matchAll(/\sid=["']([^"']+)["']/g)) {
    set.add(match[1]);
  }
  anchors.set(file, set);
}

const localResourcePattern = /(?:href|src)=["']([^"']+)["']|\[[^\]]+\]\(([^)]+)\)/g;
const isExternal = (link) => /^(https?:|mailto:|tel:|data:|#)/i.test(link);

for (const file of [...markdownFiles, ...htmlFiles]) {
  const text = fs.readFileSync(file, 'utf8');
  for (const match of text.matchAll(localResourcePattern)) {
    const raw = match[1] ?? match[2];
    if (!raw || isExternal(raw)) continue;

    const [targetRaw, hash] = raw.split('#');
    if (!targetRaw) continue;

    const decodedTarget = decodeURI(targetRaw);
    const target = path.normalize(path.join(path.dirname(file), decodedTarget));
    if (!fs.existsSync(target)) {
      failures.push(`${toRelative(file)}: missing ${raw} -> ${toRelative(target)}`);
      continue;
    }

    if (hash && target.endsWith('.html')) {
      const targetAnchors = anchors.get(target);
      if (targetAnchors && !targetAnchors.has(hash)) {
        failures.push(`${toRelative(file)}: missing anchor ${raw}`);
      }
    }
  }
}

const loadCourseManifest = () => {
  const manifestFile = path.join(assetsDir, 'course-manifest.js');
  if (!fs.existsSync(manifestFile)) {
    failures.push('assets/course-manifest.js: missing course manifest');
    return null;
  }

  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(manifestFile, 'utf8'), context, { filename: manifestFile });
  return context.window.RoboArmCourse;
};

const manifest = loadCourseManifest();
if (manifest) {
  if (!Array.isArray(manifest.sections)) {
    failures.push('assets/course-manifest.js: manifest.sections must be an array');
  } else {
    const manifestPages = [];

    manifest.sections.forEach((section, sectionIndex) => {
      if (!section.title) failures.push(`assets/course-manifest.js: section ${sectionIndex + 1} is missing title`);
      if (!Array.isArray(section.items)) {
        failures.push(`assets/course-manifest.js: section ${section.title || sectionIndex + 1} is missing items`);
        return;
      }

      section.items.forEach((item, itemIndex) => {
        if (!item.href || !item.label) {
          failures.push(`assets/course-manifest.js: section ${section.title || sectionIndex + 1}, item ${itemIndex + 1} must include href and label`);
          return;
        }

        if (path.dirname(item.href) !== '.' || path.extname(item.href) !== '.html') {
          failures.push(`assets/course-manifest.js: ${item.href} must be a same-directory html page`);
        }

        if (item.href !== 'index.html') {
          if (typeof item.description !== 'string' || item.description.length < 20) {
            failures.push(`assets/course-manifest.js: ${item.href} needs a useful card description`);
          }
          if (typeof item.icon !== 'string' || item.icon.length === 0) {
            failures.push(`assets/course-manifest.js: ${item.href} needs a card icon`);
          }
          if (item.iconColor && !allowedIconColors.has(item.iconColor)) {
            failures.push(`assets/course-manifest.js: ${item.href} has unsupported iconColor ${item.iconColor}`);
          }
        }

        manifestPages.push(item.href);
      });
    });

    const duplicatePages = manifestPages.filter((href, index) => manifestPages.indexOf(href) !== index);
    for (const href of new Set(duplicatePages)) {
      failures.push(`assets/course-manifest.js: duplicate page ${href}`);
    }

    const actualPages = htmlFiles.map((file) => path.basename(file)).sort();
    const listedPages = [...new Set(manifestPages)].sort();
    for (const page of actualPages.filter((page) => !listedPages.includes(page))) {
      failures.push(`assets/course-manifest.js: missing docs page ${page}`);
    }
    for (const page of listedPages.filter((page) => !actualPages.includes(page))) {
      failures.push(`assets/course-manifest.js: listed page does not exist ${page}`);
    }

    for (const file of htmlFiles) {
      const text = fs.readFileSync(file, 'utf8');
      const manifestIndex = text.indexOf('src="../assets/course-manifest.js"');
      const pagerIndex = text.indexOf('src="../assets/course-pager.js"');
      const navIndex = text.indexOf('src="../assets/nav.js"');
      if (!text.includes('<div class="pager"></div>')) {
        failures.push(`${toRelative(file)}: use an empty manifest-driven pager placeholder`);
      }
      if (pagerIndex < 0 || manifestIndex < 0 || pagerIndex < manifestIndex) {
        failures.push(`${toRelative(file)}: load course-pager.js after course-manifest.js`);
      }
      if (navIndex >= 0 && (manifestIndex < 0 || manifestIndex > navIndex)) {
        failures.push(`${toRelative(file)}: load course-manifest.js before nav.js`);
      }
    }

    const indexFile = path.join(docsDir, 'index.html');
    const indexText = fs.readFileSync(indexFile, 'utf8');
    if (!indexText.includes('id="course-overview"')) {
      failures.push('docs/index.html: missing course-overview placeholder');
    }
    const manifestIndex = indexText.indexOf('src="../assets/course-manifest.js"');
    const overviewIndex = indexText.indexOf('src="../assets/course-overview.js"');
    if (overviewIndex < 0 || manifestIndex < 0 || overviewIndex < manifestIndex) {
      failures.push('docs/index.html: load course-overview.js after course-manifest.js');
    }
  }
}

failures.push(...checkRobotFacts((file) => fs.readFileSync(path.join(root, file), 'utf8')));

console.log(`Checked ${scannedFiles.length} files, ${htmlFiles.length} html pages.`);

if (failures.length > 0) {
  console.error('Documentation check failed:');
  for (const failure of failures) console.error(` - ${failure}`);
  process.exitCode = 1;
} else {
  console.log('No broken local links/anchors found.');
}
