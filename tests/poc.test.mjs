import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { convert } from '../poc/bridge.mjs';
import { decode, readInput, sha } from '../poc/input.mjs';
import { answer, project } from '../poc/response.mjs';

const file = 'examples/poc/template.json';
const fixture = readInput(file);
const sample = readInput('examples/poc/answers.json').value;
const warning = JSON.parse(readFileSync('contracts/conversion-warning.json', 'utf8'));
const report = convert(fixture);
const response = answer(report, sample);
function run(...args) {
  const child = spawnSync(process.execPath, ['poc/cli.mjs', ...args], { encoding: 'utf8' });
  if (child.error) throw child.error;
  return child;
}
function mutate(change, preview = false) {
  const value = structuredClone(fixture.value);
  change(value.tree.children[0].children, value);
  return convert({ value, sha256: sha(JSON.stringify(value)) }, preview);
}

test('deterministic CLI output and a separate response projection', t => {
  const first = run(file, '--answers', 'examples/poc/answers.json');
  assert.equal(first.status, 0);
  assert.equal(first.stderr, '');
  assert.equal(first.stdout, readFileSync('examples/poc/result.json', 'utf8'));
  assert.deepEqual(JSON.parse(first.stdout).response, response);
  const folder = mkdtempSync(join(tmpdir(), 'bridge-'));
  t.after(() => rmSync(folder, { recursive: true }));
  const qr = join(folder, 'response.json');
  writeFileSync(qr, JSON.stringify(response));
  const second = run(file, '--project', qr);
  assert.equal(second.status, 0);
  assert.equal(second.stderr, '');
  const { projection, report: projectedReport } = JSON.parse(second.stdout);
  assert.deepEqual(projectedReport.operationOutcome, warning);
  assert.deepEqual(projection.map(x => [x.path, x.rmType, x.value]), [
    ['demo/review/checked', 'DV_BOOLEAN', false], ['demo/review/note', 'DV_TEXT', 'Practice session'],
  ]);
  assert.equal(report.questionnaire.meta, undefined);
  assert.equal(report.losses[0].code, 'description-omitted');
  assert.equal(report.manifest.source.sha256, sha(readFileSync(file)));
});

test('one independent warning accompanies each result without changing losses or FHIR resources', () => {
  const first = convert(fixture);
  const second = convert(fixture, true);
  const rejected = mutate(([required]) => { required.dependsOn = ['note']; });
  for (const { report, ...result } of [first, second, rejected]) {
    assert.deepEqual(report, { operationOutcome: warning });
    assert.doesNotMatch(JSON.stringify(result), /BRIDGE_CONVERSION_REVIEW/);
    assert.equal(result.coverage.warnings, result.losses.filter(l => l.severity === 'warning').length);
  }
  assert.doesNotMatch(JSON.stringify(response), /BRIDGE_CONVERSION_REVIEW/);
  first.report.operationOutcome.issue[0].details.text = 'changed';
  assert.deepEqual(second.report.operationOutcome, warning);
  assert.deepEqual(convert(fixture).report.operationOutcome, warning);
});

test('paths drive identity, labels and order do not. Exact bytes bind QR to model', () => {
  const renamed = mutate(children => {
    children[1].name = 'A revised label';
    children.reverse();
  });
  const links = r => r.manifest.nodes.map(row => row.linkId).sort();
  assert.deepEqual(links(renamed), links(report));
  assert.notEqual(renamed.questionnaire.url, report.questionnaire.url);
  assert.throws(() => project(renamed, response), /response-envelope/);
});

test('strict refuses unsupported constraints even when optional, preview accounts for every node', () => {
  for (const extra of [
    { dependsOn: ['checked'] }, { termBindings: {} }, { max: 2 }, { inContext: true },
    { rmType: 'DV_CODED_TEXT' }, { inputs: [{ type: 'TEXT', defaultValue: 'default' }] },
    { inputs: [{ type: 'TEXT', validation: {} }] }, { annotations: { expression: 'process.exit(91)' } },
    { localizedNames: { en: 'different', fr: 'Autre' } },
  ]) {
    const change = ([, note]) => Object.assign(note, extra);
    const rejected = mutate(change);
    assert.equal(rejected.status, 'rejected');
    assert.equal(rejected.questionnaire, undefined);
    const preview = mutate(change, true);
    assert.equal(preview.status, 'preview');
    assert.equal(preview.manifest.nodes.length, 4);
    assert.ok(preview.losses.some(l => l.path.endsWith('/note') && l.severity === 'error'));
  }
  const mandatory = mutate(([required]) => { required.dependsOn = ['note']; });
  assert.equal(mandatory.status, 'rejected');
  assert.equal(mutate((_, value) => { value.tree.children = []; }, true).status, 'rejected');
});

test('ambiguous, inconsistent and malformed paths, bad versions and multilingual envelopes fail', () => {
  for (const change of [
    ([a,b]) => { b.id = a.id; }, ([a,b]) => { b.aqlPath = a.aqlPath; },
    ([a,b]) => { b.aqlPath = a.aqlPath; b.nodeId = a.nodeId; },
    ([a]) => { a.aqlPath = '/\n'; }, ([a]) => { a.aqlPath = '/other[at0002]/value'; },
    ([a]) => { a.min = -1; }, (_, v) => { v.version = '2.4'; }, (_, v) => v.languages.push('fr'),
  ]) assert.throws(() => mutate(change, true));
});

test('completed responses enforce paths, answer types, cardinality, order and shape', () => {
  for (const change of [
    items => items.shift(), items => items.reverse(), items => items.push(items[0]),
    items => { items[0].linkId = 'other'; }, items => { items[0].answer = []; },
    items => { items[0].answer.push({ valueBoolean: true }); },
    items => { items[0].answer[0] = { valueBoolean: 'false' }; },
    items => { items[0].answer[0].valueString = 'ambiguous'; },
    items => { items[1].answer[0].valueString = 'first\nsecond'; },
    (_, qr) => { qr.status = 'in-progress'; }, (_, qr) => { qr.subject = {}; },
  ]) {
    const qr = structuredClone(response);
    change(qr.item[0].item[0].item, qr);
    assert.throws(() => project(report, qr));
  }
  assert.throws(() => answer(report, { ...sample, unknown: 'extra' }));
  assert.equal(project(report, answer(report, { 'demo/review/checked': true })).length, 1);
});

test('synthetic quantity limits apply locally. No invented code, system or profile', () => {
  const change = ([required]) => Object.assign(required, {
    rmType: 'DV_QUANTITY',
    inputs: [{ type: 'DECIMAL', suffix: 'magnitude' }, {
      type: 'CODED_TEXT', suffix: 'unit', list: [{ value: 'u', label: 'u', validation: {
        range: { min: 1, minOp: '>=', max: 3, maxOp: '<' },
        precision: { min: 1, minOp: '>=', max: 1, maxOp: '<=' },
      } }],
    }],
  });
  assert.equal(mutate(change).status, 'rejected');
  const preview = mutate(change, true);
  const qr = value => answer(preview, { 'demo/review/checked': value });
  const good = qr({ value: 2.9, unit: 'u' });
  assert.deepEqual(good.item[0].item[0].item[0].answer[0], { valueQuantity: { value: 2.9, unit: 'u' } });
  assert.equal(project(preview, good)[0].magnitude, 2.9);
  for (const bad of [
    { value: 3.1, unit: 'u' }, { value: 0.9, unit: 'u' }, { value: 1.12, unit: 'u' },
    { value: 2, unit: 'u' }, { value: 2.1, unit: 'other' }, { value: 2.1, unit: 'u', code: 'u' },
  ]) assert.throws(() => project(preview, qr(bad)));
});

test('bounded inputs, duplicate keys and precision failures', () => {
  for (const input of [
    '{"a":false,"\\u0061":true}', '37.0', '3.72e1', '37.199999999999999',
    '['.repeat(33) + ']'.repeat(33), JSON.stringify('a'.repeat(4097)), ' '.repeat(131072) + '{}',
    Buffer.from([0xff]),
  ]) assert.throws(() => decode(Buffer.from(input)));
  assert.equal(decode(Buffer.from('{"x":"{[\\":1}"}')).x, '{[":1}');
});

test('no URL retrieval, no echoed invalid input or source-defined code execution', t => {
  const folder = mkdtempSync(join(tmpdir(), 'bridge-'));
  t.after(() => rmSync(folder, { recursive: true }));
  const bad = join(folder, 'privateMarker.json');
  writeFileSync(bad, '{"privateMarker"');
  for (const source of [bad, 'https://example.org/privateMarker', folder]) {
    const result = run(source);
    assert.equal(result.status, 2);
    assert.equal(result.stdout, '');
    assert.doesNotMatch(result.stderr, /privateMarker/);
  }
  const source = structuredClone(fixture.value);
  source.tree.children[0].children[0].expression = 'process.exit(91)';
  writeFileSync(bad, JSON.stringify(source));
  const result = run(bad, '--answers', 'examples/poc/answers.json');
  assert.equal(result.status, 2);
  assert.equal(JSON.parse(result.stdout).status, 'rejected');
  assert.doesNotMatch(result.stdout, /process\.exit/);
});
