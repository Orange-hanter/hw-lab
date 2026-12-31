import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const has = (command) => !spawnSync(command, ['--version']).error;
const missing = ['cmake', 'c++', 'python3'].filter((command) => !has(command));

// Логика прошивки собирается обычным компилятором и сверяется с моделью из assets/ (firmware/ лежит рядом с course/).
test('firmware logic matches the course model', { skip: missing.length > 0 && `нет: ${missing.join(', ')}` }, () => {
  const script = fileURLToPath(new URL('../../firmware/test/run.sh', import.meta.url));
  const { status, stdout, stderr } = spawnSync(script, { encoding: 'utf8', timeout: 180_000 });
  assert.equal(status, 0, `${stdout}${stderr}`);
});
