import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// The archive test runs these same contracts against the extracted package.
const root = process.env.EXAM_TEST_PACKAGE || fileURLToPath(new URL('../', import.meta.url));
const read = file => readFileSync(join(root, file), 'utf8');
const manifest = JSON.parse(read('package.json'));
const plugin = await import(pathToFileURL(join(root, manifest.exports['.'])).href);

test('a DSH bundle with a matching Cordis entry and no install hooks', () => {
  assert.equal(manifest.name, 'dsh-exam-revision');
  assert.equal(manifest.engines.dsh, '^0.3.0-rc.2');
  const patch = read(manifest.dsh.bundle.patch).replaceAll('\r', '').trim();
  assert.equal(patch, `- insert:\n    - id: ${manifest.name}\n      name: ${manifest.name}`);
  assert.deepEqual(plugin.inject, ['skills']);
  assert.deepEqual(Object.keys(manifest.scripts), ['test']);
  assert.deepEqual(Object.keys(manifest.dependencies ?? {}), []);
});

test('registers one discoverable skill with its own resource directory', () => {
  const entries = [];
  plugin.apply({ skills: { register: entry => entries.push(entry) } });
  assert.equal(entries.length, 1);
  const [skill] = entries;
  assert.equal(skill.name, 'exam-revision');
  assert.equal(skill.source, 'runtime');
  assert.deepEqual(skill.invocation, { userInvocable: true, modelInvocable: true });
  assert.equal(skill.resourceBase.kind, 'directory');
  assert.equal(resolve(skill.resourceBase.path), resolve(root));
  assert.equal(skill.path, join(root, 'SKILL.md'));
  assert.match(skill.description, /期末复习/);
  assert.match(skill.content, /load_workspace_dependencies/);
  assert.match(skill.content, /examples\/demo-inputs/);
  assert.match(skill.content, /session\.py status/);
  const original = read('SKILL.md').replaceAll('\r', '').split('\n---\n').slice(1).join('\n---\n').trim();
  assert.ok(original.includes('scripts/check_pack.py'));
  assert.ok(skill.content.endsWith(original));
  assert.doesNotMatch(skill.content, /^---\s*\nname:/m);
  assert.match(skill.content, /dsh\/collect\.py/);
  for (const [, path] of skill.content.matchAll(/\b((?:dsh|scripts|references)\/[a-z_-]+\.(?:py|md))\b/g)) {
    assert.ok(statSync(join(skill.resourceBase.path, path)).isFile(), path);
  }
});

test('both locales describe the chat entry and a transparent icon ships', () => {
  for (const locale of ['zh', 'en']) {
    const file = manifest.exports['./locale/*.json'].replace('*', locale);
    const { meta } = JSON.parse(read(file));
    assert.ok(meta.title.length > 2);
    assert.match(meta.description, /\/exam-revision/);
  }
  const icon = readFileSync(join(root, manifest.exports['./icon']));
  assert.equal(icon.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
  assert.equal(icon.readUInt32BE(16), icon.readUInt32BE(20));
  assert.equal(icon[25], 6);
  assert.ok(icon.length < 256 * 1024);
});
