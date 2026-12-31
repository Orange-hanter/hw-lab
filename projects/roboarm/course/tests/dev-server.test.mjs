import test from 'node:test';
import assert from 'node:assert/strict';
import { getContentType, resolveRequestPath } from '../scripts/serve-docs.mjs';

const root = new URL('..', import.meta.url);

test('resolveRequestPath serves docs, assets, and rejects traversal', () => {
  assert.equal(resolveRequestPath('/', root).relativePath, 'docs/index.html');
  assert.equal(resolveRequestPath('/docs/playground.html', root).relativePath, 'docs/playground.html');
  assert.equal(resolveRequestPath('/assets/style.css', root).relativePath, 'assets/style.css');
  assert.equal(resolveRequestPath('/../README.md', root), null);
  assert.equal(resolveRequestPath('/README.md', root), null);
});

test('getContentType returns browser-friendly static asset types', () => {
  assert.equal(getContentType('index.html'), 'text/html; charset=utf-8');
  assert.equal(getContentType('style.css'), 'text/css; charset=utf-8');
  assert.equal(getContentType('nav.js'), 'text/javascript; charset=utf-8');
  assert.equal(getContentType('course.mjs'), 'text/javascript; charset=utf-8');
  assert.equal(getContentType('part.stl'), 'application/octet-stream');
});
