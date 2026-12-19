import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { applyEvaluation, expressionRequest } from './expressions.ts'
import { blank, buildForm, newRowSize, preview } from './model.ts'

function file(name: string) {
  return readFileSync(new URL('../../../' + name, import.meta.url), 'utf8')
}

function form(...item: unknown[]) {
  return buildForm({ resourceType: 'Questionnaire', status: 'draft', item }, '4.0.1')
}

test('technical absence alternatives block every generic answer and expression session', () => {
  const regular = { linkId: 'personal', type: 'boolean', text: 'Prior symptom' }
  const id = 'bridge-absence-' + 'e'.repeat(24)
  const item = [regular, { type: 'group', repeats: true, linkId: 'family',
    extension: [{ url: 'urn:test:hidden' }], item: [{ ...regular, linkId: 'renamed', text: '  [BRIDGE] reason' }] }]
  const scenarios = [{ item }, { id }, { url: 'https://example.org/' + id },
    ...['bridge-absent', 'bridge-no-child', 'bridge-empty', 'BRIDGE-reason-10'].map(linkId => ({
      item: [regular, { ...regular, linkId }]
    }))]
  for (const release of ['4.0.1', '4.3.0', '5.0.0']) for (const fields of scenarios) {
    for (const session of (release === '4.0.1' ? [true, false] : [false])) {
      const f = buildForm({ resourceType: 'Questionnaire', status: 'draft', item: [regular], ...fields }, release, session)
      assert.match(f.issue!, /Absence choices/)
      assert.equal(f.items.length, 0)
      assert.equal(f.session, undefined)
      assert.equal(preview(f).json, null)
    }
  }
  assert.equal(form({ ...regular, linkId: 'bridge-reasoning', text: 'Withheld' }).items.length, 1)
})

test('linked draft matches the exact response checked by the HL7 fixture', () => {
  const f = buildForm(JSON.parse(file('examples/data/measurements/questionnaire.json')), '4.0.1')
  const items = f.items[0].rows[0].items
  assert.equal(preview(f).json, null)
  assert.deepEqual(preview(f).gaps, ['One reading'])
  items[1].rows[0].value = '0'
  assert.deepEqual(preview(f).gaps, ['Height in centimetres'])
  items[0].rows[0].value = '171.20'
  assert.equal(preview(f).json, null)
  items[0].rows[0].unit = 'cm'
  assert.equal(preview(f).json, file('validation/workbench/fhir/measurements-response.json'))
})

test('group instances and repeated answers preserve order, omit blanks and keep false distinct', () => {
  const q = JSON.parse(file('examples/conversion/generated-measurements.json')).questionnaire
  const f = buildForm(q, '4.0.1')
  const trial = f.items[0].rows[0].items[0]
  const [connected, note] = trial.rows[0].items
  connected.rows[0].value = 'false'
  note.rows[0].value = 'first'
  note.rows.push(blank(note), { ...blank(note), value: 'second' })
  assert.equal(newRowSize(trial), 5)
  trial.rows.push(blank(trial))
  const cycles = trial.rows[1].items[2]
  cycles.rows[0].value = '0'
  const draft = JSON.parse(preview(f).json!)
  assert.deepEqual(Object.keys(draft), ['resourceType', 'status', 'item'])
  const [a, b] = draft.item[0].item
  assert.equal(a.linkId, b.linkId)
  assert.deepEqual(a.item[0].answer, [{ valueBoolean: false }])
  assert.deepEqual(a.item[1].answer, [{ valueString: 'first' }, { valueString: 'second' }])
  assert.equal(b.item.length, 1)
  assert.deepEqual(b.item[0].answer, [{ valueInteger: 0 }])
})

test('numeric tokens stay exact and cannot be injected through text or units', () => {
  const f = form({ linkId: 'a', type: 'decimal' }, { linkId: 'b', type: 'quantity' })
  const [decimal, quantity] = f.items.map(item => item.rows[0])
  decimal.value = '9007199254740993.00000000000000000000200'
  quantity.value = '-0.0500'
  quantity.unit = 'g","subject":"foo'
  const response = preview(f).json!
  assert.ok(response.includes('"valueDecimal": ' + decimal.value))
  assert.ok(response.includes('"value": -0.0500'))
  const value = JSON.parse(response).item[1].answer[0].valueQuantity
  assert.deepEqual(value, { value: -0.05, unit: quantity.unit })
  for (const token of ['1e5', '01', '1,2', '1.', '1\n', 'NaN', '1,"a":3', '9'.repeat(65)]) {
    decimal.value = token
    assert.equal(preview(f).json, null)
  }
})

test('invisible answer, unit or option cannot produce a draft', () => {
  const f = form({ linkId: 'n', type: 'text', required: true }, { linkId: 's', type: 'string' },
    { linkId: 'q', type: 'quantity' })
  const [note, name, quantity] = f.items.map(i => i.rows[0])
  quantity.value = '0'
  for (const value of ['\u00a0', '\u0301', '\u200b', '\u2800', '\u3164', 'a\u202eb']) {
    name.value = note.value = quantity.unit = value
    const result = preview(f)
    assert.deepEqual([result.answered, result.invalid, result.gaps.length, result.json], [0, 3, 1, null])
    const coded = form({ linkId: 'c', type: 'choice', answerOption: [{ valueCoding: { code: value } }] })
    assert.equal(preview(coded).unsupported, 1)
  }
  name.value = 'A\u030A'
  note.value = 'Første\nAndre'
  quantity.unit = 'µg'
  const values = JSON.parse(preview(f).json!).item
  assert.equal(values[0].answer[0].valueString, note.value)
  assert.equal(values[1].answer[0].valueString, name.value)
  assert.equal(values[2].answer[0].valueQuantity.unit, 'µg')
})

test('validates calendar dates, integer bounds and declared text limits', () => {
  const f = form({ linkId: 'a', type: 'date' }, { linkId: 'b', type: 'integer' },
    { linkId: 'c', type: 'text', maxLength: 2 })
  const [date, integer, text] = f.items.map(item => item.rows[0])
  date.value = '2025-02-29'
  integer.value = '-2147483648'
  text.value = 'abc'
  assert.equal(preview(f).invalid, 3)
  date.value = '2024-02-29'
  integer.value = '-2147483647'
  text.value = '😊z'
  assert.deepEqual(JSON.parse(preview(f).json!).item.map((v: { answer: unknown[] }) => v.answer[0]),
    [{ valueDate: '2024-02-29' }, { valueInteger: -2147483647 }, { valueString: '😊z' }])
})

test('single sibling conditions stay within each repetition and disabled answers block export', () => {
  const f = form({ linkId: 'g', type: 'group', repeats: true, item: [
    { linkId: 'x', type: 'boolean' },
    { linkId: 'y', type: 'string', required: true, enableWhen: [{ question: 'x', operator: '=', answerBoolean: false }] },
    { linkId: 'z', type: 'string', enableWhen: [{ question: 'x', operator: 'exists', answerBoolean: true }] }
  ] })
  f.items[0].rows.push(blank(f.items[0]))
  const [first, second] = f.items[0].rows
  first.items[0].rows[0].value = 'false'
  first.items[1].rows[0].value = 'synthetic'
  const children = () => preview(f).views[0].rows.map(row => row.children.map(child => child.disabled))
  assert.deepEqual(children(), [[false, false, false], [false, true, true]])
  second.items[0].rows[0].value = 'true'
  first.items[0].rows[0].value = 'true'
  assert.deepEqual(children(), [[false, true, false], [false, true, false]])
  assert.equal(preview(f).json, null)
  assert.ok(preview(f).views[0].rows[0].children[1].conflict)
  first.items[1].rows[0].value = ''
  assert.ok(preview(f).json)
})

test('coding identity is version specific and keeps supplied display, system and code', () => {
  const code = { code: 'A', system: 'https://example.org', version: '1.2', display: 'Synthetic' }
  const q = { resourceType: 'Questionnaire', status: 'draft', url: 'https://example.org/q', version: '2', item: [
    { linkId: 'a', type: 'coding', answerConstraint: 'optionsOnly', answerOption: [{ valueCoding: code }] },
    { linkId: 'b', type: 'date', enableWhen: [{ question: 'a', operator: '=', answerCoding: { ...code } }] }
  ] }
  const f = buildForm(q, '5.0.0')
  assert.ok(preview(f).views[1].disabled)
  f.items[0].rows[0].value = '0'
  assert.ok(!preview(f).views[1].disabled)
  assert.deepEqual(JSON.parse(preview(f).json!).item[0].answer, [{ valueCoding: code }])
  q.item[1].enableWhen![0].answerCoding.version = '2'
  assert.equal(preview(buildForm(q, '5.0.0')).unsupported, 1)
  assert.ok(preview(buildForm(q, '4.3.0')).unsupported)
  assert.ok(buildForm({ ...q, url: undefined }, '5.0.0').issue)
})

test('item issues, including hidden descendants, prevent a partial response', () => {
  const q = JSON.parse(file('examples/reverse/inputs/intake-constraints.json'))
  const f = buildForm(q, '4.0.1')
  f.items[3].rows[0].value = '1'
  assert.equal(preview(f).unsupported, 2)
  assert.equal(preview(f).json, null)
  for (const item of [{ type: 'reference' }, { type: 'text', initial: [{ valueString: 'x' }] },
    { type: 'choice', answerValueSet: 'https://example.org/v' }, { type: 'boolean', modifierExtension: [{}] }]) {
    const g = form({ linkId: 'a', type: 'boolean' }, { linkId: 'b', type: 'group',
      enableWhen: [{ question: 'a', operator: '=', answerBoolean: true }], item: [{ linkId: 'c', ...item }] })
    g.items[0].rows[0].value = 'false'
    assert.equal(preview(g).unsupported, 1)
    assert.equal(preview(g).json, null)
  }
})

test('read-only groups inherit protection and malformed structures are refused', () => {
  const field = { linkId: 'a', type: 'string' }
  const locked = form({ linkId: 'b', type: 'group', readOnly: true, item: [field] })
  assert.ok(locked.items[0].rows[0].items[0].readOnly)
  assert.ok(form(field, field).issue)
  assert.ok(form(...Array.from({ length: 129 }, (_, i) => ({ ...field, linkId: String(i) }))).issue)
  let nested: unknown = field
  for (let i = 0; i < 8; i++) nested = { linkId: String(i), type: 'group', item: [nested] }
  assert.ok(form(nested).issue)
})

test('the dedicated M6 session binds the launch, editable answers, trace and response metadata', async () => {
  const source = file('examples/sdc/expressions/request.json')
  const request = JSON.parse(source)
  const q = request.questionnaire
  assert.ok(buildForm(q, '4.0.1').issue) // ordinary preview refuses arbitrary expressions
  const f = buildForm(q, '4.0.1', true)
  assert.equal(expressionRequest(source, f, true), source)
  assert.throws(() => expressionRequest(source.replace('%patient.active', 'true'), f, true))
  const bad = buildForm(q, '4.0.1', true)
  bad.items[1].rows[0].value = '1.3'
  assert.throws(() => expressionRequest(source, bad, false))
  const target = file('examples/sdc/expressions/resource.json')
  const resource = JSON.parse(target)
  const trace = [{ role: 'enableWhenExpression', pointer: '/questionnaire/item/4/extension/0/valueExpression', status: 'ENABLED' },
    { role: 'enableWhen', pointer: '/questionnaire/item/5/enableWhen/0', status: 'ENABLED' }]
  const date = '2026-12-19'
  const digest = (value: string) => createHash('sha256').update(value).digest('hex')
  function reply(output = target, input = source, steps = trace) {
    const report = { operation: 'expressions', mode: 'synthetic-only', status: 'review', date,
      clinicalApproval: false, persisted: false, fhirVersion: '4.0.1', sdcVersion: '4.0.0',
      clinicalEquivalence: 'not-assessed', independentValidation: 'not-run',
      questionnaire: resource.questionnaire, sourceSha256: digest(input), targetSha256: digest(output),
      traceEntries: steps.length }
    return { result: JSON.stringify({ resource: JSON.parse(output), trace: steps, warnings: [], report }), target: output }
  }
  await assert.rejects(applyEvaluation(f, reply(target, source, []), source, date))
  await assert.rejects(applyEvaluation(f, reply(target, source, [...trace, trace[0]]), source, date))
  await assert.rejects(applyEvaluation(f, reply(target, source,
    [{ ...trace[0], pointer: '/questionnaire/item/4/extension/1/valueExpression' }, trace[1]]), source, date))
  for (const edit of [{ item: [{ linkId: 'hidden' }] }, { answer: undefined }]) {
    const altered = JSON.parse(target)
    Object.assign(altered.item[3], edit)
    await assert.rejects(applyEvaluation(f, reply(JSON.stringify(altered)), source, date))
  }
  await assert.rejects(applyEvaluation(f, reply(), source + ' ', date))
  for (const changed of [
    target.replace('Patient/synthetic-demo', 'Patient/synthetic-other'),
    target.replace('"valueInteger": 0', '"valueInteger": 1'),
    target.replace('"valueBoolean": false', '"valueInteger": 0'),
    JSON.stringify({ ...resource, item: [...resource.item, resource.item[0]] }),
  ]) await assert.rejects(applyEvaluation(f, reply(changed), source, date))
  const state = await applyEvaluation(f, reply(), source, date)
  assert.equal(state.json, target)
  assert.equal(state.form.items[0].rows[0].value, 'false')
  assert.ok(state.form.items[3].readOnly)
  assert.equal(preview(state.form).json, null) // local serializer cannot replace evaluated result
  state.form.items[0].rows[0].value = ''
  const edit = JSON.parse(expressionRequest(source, state.form, false))
  assert.equal(edit.phase, 'recalculate')
  assert.deepEqual(edit.launch, request.launch)
  assert.deepEqual(edit.response, { ...resource, item: resource.item.slice(1) })
  const recalculate = JSON.stringify(edit)
  await assert.rejects(applyEvaluation(state.form, reply(target, recalculate), recalculate, date))
})

test('unsupported profiles, security labels and partial forms do not create a draft', () => {
  const base = { resourceType: 'Questionnaire', status: 'active', item: [{ linkId: 'x', type: 'string' }] }
  for (const more of [{ meta: { profile: ['https://example.org/profile'] } },
    { meta: { security: [{ code: 'restricted' }] } }, { meta: { tag: [{ code: 'SUBSETTED' }] } },
    { effectivePeriod: { end: '2020-12-31' } }, { implicitRules: 'https://example.org/rules' }]) {
    const f = buildForm({ ...base, ...more }, '4.0.1')
    assert.ok(f.issue)
    assert.equal(preview(f).json, null)
  }
})
