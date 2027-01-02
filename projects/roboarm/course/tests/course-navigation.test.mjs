import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';

const root = new URL('..', import.meta.url);

const loadCourseManifest = () => {
  const manifestUrl = new URL('../assets/course-manifest.js', import.meta.url);
  assert.equal(fs.existsSync(manifestUrl), true, 'assets/course-manifest.js should exist');

  const context = { window: {} };
  vm.runInNewContext(fs.readFileSync(manifestUrl, 'utf8'), context);
  return context.window.RoboArmCourse;
};

const runNav = ({ manifest, path = '/docs/alpha.html' }) => {
  const navSource = fs.readFileSync(new URL('../assets/nav.js', import.meta.url), 'utf8');
  const target = { innerHTML: '' };
  const context = {
    location: { pathname: path },
    document: {
      getElementById(id) {
        return id === 'nav' ? target : null;
      },
    },
    window: {
      RoboArmCourse: manifest,
    },
  };

  vm.runInNewContext(navSource, context);
  return target.innerHTML;
};

const runCourseOverview = ({ manifest }) => {
  const overviewUrl = new URL('../assets/course-overview.js', import.meta.url);
  assert.equal(fs.existsSync(overviewUrl), true, 'assets/course-overview.js should exist');

  const target = { innerHTML: '' };
  const context = {
    document: {
      getElementById(id) {
        return id === 'course-overview' ? target : null;
      },
    },
    window: {
      RoboArmCourse: manifest,
    },
  };

  vm.runInNewContext(fs.readFileSync(overviewUrl, 'utf8'), context);
  return target.innerHTML;
};

const runCoursePager = ({ manifest, pathname }) => {
  const pagerUrl = new URL('../assets/course-pager.js', import.meta.url);
  assert.equal(fs.existsSync(pagerUrl), true, 'assets/course-pager.js should exist');

  const target = { innerHTML: '' };
  const context = {
    location: { pathname },
    document: {
      querySelector(selector) {
        return selector === '.pager' ? target : null;
      },
    },
    window: {
      RoboArmCourse: manifest,
    },
  };

  vm.runInNewContext(fs.readFileSync(pagerUrl, 'utf8'), context);
  return target.innerHTML;
};

test('nav.js renders navigation from the external course manifest', () => {
  const html = runNav({
    manifest: {
      sections: [
        {
          title: 'Test section',
          items: [
            { href: 'alpha.html', label: 'Alpha lesson' },
            { href: 'beta.html', label: 'Beta lesson' },
          ],
        },
      ],
    },
  });

  assert.match(html, /Test section/);
  assert.match(html, /Alpha lesson/);
  assert.match(html, /Beta lesson/);
  assert.match(html, /href="alpha\.html" class="active"/);
  assert.doesNotMatch(html, /Базовые принципы/);
});

test('course manifest lists every docs page exactly once', () => {
  const manifest = loadCourseManifest();
  const manifestPages = manifest.sections.flatMap((section) => section.items.map((item) => item.href));
  const actualPages = fs.readdirSync(new URL('../docs', import.meta.url))
    .filter((file) => file.endsWith('.html'))
    .sort();

  assert.deepEqual([...manifestPages].sort(), actualPages);
  assert.equal(new Set(manifestPages).size, manifestPages.length, 'manifest should not repeat pages');

  for (const href of manifestPages) {
    assert.equal(path.dirname(href), '.', `manifest href should be a same-directory docs page: ${href}`);
    assert.equal(path.extname(href), '.html');
  }
});

test('course manifest gives overview metadata for every lesson page', () => {
  const manifest = loadCourseManifest();
  const lessonItems = manifest.sections
    .flatMap((section) => section.items)
    .filter((item) => item.href !== 'index.html');

  assert.ok(lessonItems.length > 0);
  for (const item of lessonItems) {
    assert.equal(typeof item.description, 'string', `${item.href} should have a card description`);
    assert.ok(item.description.length >= 20, `${item.href} description should be useful`);
    assert.equal(typeof item.icon, 'string', `${item.href} should have a card icon`);
    assert.ok(item.icon.length > 0, `${item.href} icon should not be empty`);
  }
});

test('course manifest places calibration after construction', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const partsIndex = hrefs.indexOf('parts-3d.html');
  const calibrationIndex = hrefs.indexOf('calibration.html');
  const calibration = pages[calibrationIndex];

  assert.ok(partsIndex >= 0, 'parts-3d.html should be listed');
  assert.equal(calibrationIndex, partsIndex + 1, 'calibration.html should follow construction');
  assert.equal(calibration.label, 'Калибровка и первое движение');
  assert.equal(calibration.icon, '§12');
  assert.match(calibration.description, /PWM|нулев/i);
});

test('course manifest places firmware after calibration', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const calibrationIndex = hrefs.indexOf('calibration.html');
  const firmwareIndex = hrefs.indexOf('firmware.html');
  const firmware = pages[firmwareIndex];

  assert.ok(calibrationIndex >= 0, 'calibration.html should be listed');
  assert.equal(firmwareIndex, calibrationIndex + 1, 'firmware.html should follow calibration');
  assert.equal(firmware.label, 'Прошивка FK/IK на ESP32');
  assert.equal(firmware.icon, '§13');
  assert.match(firmware.description, /ESP32|PWM|FK\/IK/i);
});

test('course manifest places trajectories after firmware', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const firmwareIndex = hrefs.indexOf('firmware.html');
  const trajectoriesIndex = hrefs.indexOf('trajectories.html');
  const trajectories = pages[trajectoriesIndex];

  assert.ok(firmwareIndex >= 0, 'firmware.html should be listed');
  assert.equal(trajectoriesIndex, firmwareIndex + 1, 'trajectories.html should follow firmware');
  assert.equal(trajectories.label, 'Траектории и плавное движение');
  assert.equal(trajectories.icon, '§14');
  assert.match(trajectories.description, /скорост|ускор|траектор/i);
});

test('course manifest places accuracy debugging after trajectories', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const trajectoriesIndex = hrefs.indexOf('trajectories.html');
  const accuracyIndex = hrefs.indexOf('accuracy-debugging.html');
  const accuracy = pages[accuracyIndex];

  assert.ok(trajectoriesIndex >= 0, 'trajectories.html should be listed');
  assert.equal(accuracyIndex, trajectoriesIndex + 1, 'accuracy-debugging.html should follow trajectories');
  assert.equal(accuracy.label, 'Ошибки, люфт и точность');
  assert.equal(accuracy.icon, '§15');
  assert.match(accuracy.description, /люфт|точност|ошиб/i);
});

test('course manifest places safety limits after accuracy debugging', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const accuracyIndex = hrefs.indexOf('accuracy-debugging.html');
  const safetyIndex = hrefs.indexOf('safety-limits.html');
  const safety = pages[safetyIndex];

  assert.ok(accuracyIndex >= 0, 'accuracy-debugging.html should be listed');
  assert.equal(safetyIndex, accuracyIndex + 1, 'safety-limits.html should follow accuracy debugging');
  assert.equal(safety.label, 'Безопасность и ограничения');
  assert.equal(safety.icon, '§16');
  assert.match(safety.description, /лимит|безопас|столкнов/i);
});

test('course manifest ends with capstone projects', () => {
  const manifest = loadCourseManifest();
  const pages = manifest.sections.flatMap((section) => section.items);
  const hrefs = pages.map((item) => item.href);
  const safetyIndex = hrefs.indexOf('safety-limits.html');
  const capstoneIndex = hrefs.indexOf('capstone-projects.html');
  const capstone = pages[capstoneIndex];

  assert.ok(safetyIndex >= 0, 'safety-limits.html should be listed');
  assert.equal(capstoneIndex, safetyIndex + 1, 'capstone-projects.html should follow safety limits');
  assert.equal(capstoneIndex, pages.length - 1, 'capstone projects should close the course');
  assert.equal(capstone.label, 'Финальные мини-проекты');
  assert.equal(capstone.icon, '§17');
  assert.match(capstone.description, /pick-and-place|проект|траектор/i);
});

test('course overview renders cards from the external course manifest', () => {
  const html = runCourseOverview({
    manifest: {
      sections: [
        {
          title: 'Документация',
          items: [{ href: 'index.html', label: 'Intro' }],
        },
        {
          title: 'Dynamic section',
          items: [
            {
              href: 'lesson.html',
              label: 'Dynamic lesson',
              description: 'A useful description for a generated course card.',
              icon: '§A',
              iconColor: 'green',
            },
          ],
        },
      ],
    },
  });

  assert.match(html, /Dynamic section/);
  assert.match(html, /href="lesson\.html"/);
  assert.match(html, /Dynamic lesson/);
  assert.match(html, /A useful description/);
  assert.match(html, /class="icon green"/);
  assert.doesNotMatch(html, /Intro/);
});

test('course pager renders previous and next links from manifest order', () => {
  const manifest = {
    sections: [
      {
        title: 'Course',
        items: [
          { href: 'intro.html', label: 'Intro' },
          { href: 'middle.html', label: 'Middle' },
          { href: 'end.html', label: 'End' },
        ],
      },
    ],
  };

  const middle = runCoursePager({ manifest, pathname: '/docs/middle.html' });
  assert.match(middle, /href="intro\.html"/);
  assert.match(middle, /← Intro/);
  assert.match(middle, /href="end\.html"/);
  assert.match(middle, /End →/);

  const first = runCoursePager({ manifest, pathname: '/docs/intro.html' });
  assert.match(first, /<span><\/span>/);
  assert.match(first, /href="middle\.html"/);

  const last = runCoursePager({ manifest, pathname: '/docs/end.html' });
  assert.match(last, /href="middle\.html"/);
  assert.match(last, /<span><\/span>$/);
});