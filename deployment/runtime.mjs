// One synthetic run. No arguments, listeners, patient input, persistent store or output files.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { closeSync, mkdirSync, mkdtempSync, openSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { resolve } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { blank, buildForm, preview } from './model.ts'

const requestHash = '19849bd8001d2dcbec21e4f1598b2112ae8f90b35f07fb7a7635d194edec1a43'
const responseHash = '0e8ee1d8594fb9baf6465a50cd62460e5416366da5eed130305a5d283cf1834d'
const data = 'examples/data/measurements/'
const hash = bytes => createHash('sha256').update(bytes).digest('hex')
const read = file => readFileSync(file, 'utf8')
const work = mkdtempSync(resolve(tmpdir(), 'synthetic-'))
const run = (cmd, args, options) => execFileSync(cmd, args, {
  timeout: 90000, stdio: ['ignore', 'pipe', 'pipe'], maxBuffer: 1024 * 1024, ...options
})
const java = (args, options) => run('java', [
  '-Duser.home=' + work, '-Djava.io.tmpdir=' + work, '-Duser.language=en', '-Duser.country=US',
  '-Duser.timezone=UTC', '-Djavax.xml.accessExternalDTD=', '-Djavax.xml.accessExternalSchema=',
  '-Djdk.xml.maxElementDepth=128', ...args
], options)

// The original event and source context stay separate from the new launch time.
function retrieve() {
  const before = readFileSync('prefix'), after = readFileSync('suffix')
  const join = composition => Buffer.concat([before, composition, after])
  const composition = readFileSync('composition.json')
  assert.equal(hash(join(composition)), requestHash)
  const { launch, contexts, source } = JSON.parse(join(composition))
  const [{ id }] = source.records
  const db = new DatabaseSync(':memory:')
  try {
    db.exec('CREATE TABLE records(subject TEXT, id TEXT, payload BLOB, PRIMARY KEY(subject,id)) STRICT')
    db.prepare('INSERT INTO records VALUES (?,?,?)').run(contexts[id].subject, id, composition)
    const select = db.prepare('SELECT payload FROM records WHERE subject=? AND id=?')
    assert.equal(select.get('Patient/other', id), undefined)
    assert.equal(select.get(launch.subject, 'missing'), undefined)
    const { payload } = select.get(launch.subject, id)
    const request = join(payload)
    assert.equal(hash(request), requestHash)
    return { request, snapshot: Buffer.from(payload).toString('utf8') }
  } finally {
    db.close()
  }
}

function checkComposition(snapshot) {
  const { opt } = JSON.parse(read(data + 'model.json'))
  const input = JSON.stringify({ xml: opt.xml, samples: { retrieved: snapshot } })
  const path = resolve(work, 'sdk.json')
  writeFileSync(path, input)
  const fd = openSync(path, 'r')
  try {
    const result = JSON.parse(java(['-Xmx512m', '-cp', 'sdk-classes:' + read('sdk.cp'), 'ValidateComposition'],
      { stdio: [fd, 'pipe', 'pipe'] }))
    assert.equal(result.templateId, opt.templateId)
    assert.equal(result.webTemplate, '2.3')
    assert.equal(result.samples.retrieved.rmViolations, 0)
    assert.equal(result.samples.retrieved.templateViolations, 0)
  } finally {
    closeSync(fd)
  }
  // SDK serialization can normalize scale. Only the retrieved bytes go to population.
}

function populate(request) {
  const input = resolve(work, 'input.json'), result = resolve(work, 'result.json')
  writeFileSync(input, request)
  const call = (op, ...extra) => java(['-Xmx256m', '-cp', 'bridge-classes:' + read('core.cp'),
    'org.openehr.bridge.Main', op, 'populate', input, '2026-12-18', ...extra])
  const bytes = call('sdc')
  writeFileSync(result, bytes)
  const { report, sources, coverage, fieldPolicies } = JSON.parse(bytes)
  assert.equal(report.status, 'review')
  assert.equal(report.clinicalApproval, false)
  assert.equal(report.sourceSha256, requestHash)
  assert.equal(report.targetSha256, responseHash)
  assert.deepEqual(sources.map(x => x.decision), ['selected'])
  assert.deepEqual([coverage.answers, coverage.groups, coverage.missingOptional], [6, 2, 1])
  // sdc-export recomputes and checks the entire envelope before emitting the exact response.
  const qr = call('sdc-export', result)
  assert.equal(hash(qr), responseHash)
  return { qr, fieldPolicies }
}

function checkFhir(form, qr) {
  for (const { name, version } of JSON.parse(read('hl7.json')).packages) {
    const dir = resolve(work, '.fhir/packages', name + '#' + version)
    mkdirSync(dir, { recursive: true })
    run('tar', ['-xzf', name + '.tgz', '--no-same-owner', '-C', dir])
  }
  writeFileSync(resolve(work, 'form.json'), form)
  writeFileSync(resolve(work, 'draft.json'), qr)
  java(['-Xmx2g', '-jar', resolve('validator_cli.jar'), '-version', '4.0.1', '-tx', 'n/a',
    '-no-http-access', '-allow-example-urls', 'true', '-ig', 'form.json', '-questionnaire', 'required',
    '-output', 'outcomes.json', 'form.json', 'draft.json'], { cwd: work, timeout: 180000 })
  // A successful process exit can still contain validation errors.
  const outcomes = JSON.parse(read(resolve(work, 'outcomes.json')))
  assert.equal(outcomes.resourceType, 'Bundle')
  const pending = new Map([['form.json', 2], ['draft.json', 3]])
  for (const { resource } of outcomes.entry) {
    assert.equal(resource.resourceType, 'OperationOutcome')
    const names = resource.extension.filter(e => e.url === 'http://hl7.org/fhir/StructureDefinition/operationoutcome-file')
    assert.equal(names.length, 1)
    const name = names[0].valueString
    assert.equal(resource.issue.length, pending.get(name))
    assert(pending.delete(name))
    for (const issue of resource.issue) assert.equal(issue.severity, 'warning')
  }
  assert.equal(pending.size, 0)
}

// Exercise the workbench view model headlessly. This fixed adapter is display-only.
// Retain the Java export as the authority for context, unit codes and answer bytes.
function render(form, qr, policies) {
  const model = buildForm(JSON.parse(form), '4.0.1')
  const draft = JSON.parse(qr, (_, value, context) => typeof value === 'number' ? context.source : value)
  assert.equal(draft.questionnaire, model.canonical)
  assert.equal(draft.status, 'in-progress')
  const [group] = model.items
  group.rows = draft.item.map(occurrence => {
    assert.equal(occurrence.linkId, group.linkId)
    const row = blank(group)
    for (const field of row.items) {
      const answers = occurrence.item.find(item => item.linkId === field.linkId)?.answer
      field.readOnly = policies[field.linkId] === 'read-only' ||
        (policies[field.linkId] === 'when-absent' && !!answers)
      if (answers) field.rows = answers.map(({ valueQuantity, valueInteger, valueString }) => ({
        items: [], value: valueQuantity?.value ?? valueInteger ?? valueString, unit: valueQuantity?.unit ?? ''
      }))
    }
    return row
  })
  const view = preview(model)
  assert.deepEqual([view.invalid, view.unsupported, view.gaps.length, view.questions, view.answered], [0, 0, 0, 6, 5])
  const rows = view.views[0].rows.map(group => group.children)
  assert.deepEqual(rows.map(row => row.map(v => v.item.readOnly)), [[true, true, false], [true, false, false]])
  assert.deepEqual(rows.map(row => row[0].rows[0].row.value), ['171.20', '172.5'])
  assert.deepEqual(rows.map(row => row[1].rows[0].row.value), ['0', ''])
  assert.deepEqual(rows.map(row => row[2].rows.length), [2, 1])
}

try {
  assert.equal(process.argv.length, 2)
  const { request, snapshot } = retrieve()
  console.log('SQLite in memory passed retrieval and two isolation checks.')
  checkComposition(snapshot)
  console.log('EHRbase SDK passed RM and Web Template checks.')
  const { qr, fieldPolicies } = populate(request)
  console.log('SDC population and replay matched the expected in-progress draft.')
  const form = readFileSync(data + 'questionnaire.json')
  checkFhir(form, qr)
  console.log('HL7 R4 checked the form and draft with zero errors and five warnings.')
  render(form, qr, fieldPolicies)
  console.log('Headless preview passed for two groups and six answers. Synthetic review only.')
} catch {
  console.error('Synthetic exercise failed. No record or parser diagnostics emitted.')
  process.exitCode = 1
} finally {
  rmSync(work, { recursive: true, force: true })
}
