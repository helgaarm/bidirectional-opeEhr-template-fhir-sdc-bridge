import { strict as assert } from 'node:assert'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { readFile } from './api.ts'
import { assets, display, section } from './files.ts'
import { conversionWarning, conversionWarningDisplay, requireConversionWarning } from './results.ts'
import { cardinality, detect, diagnostic, workspace, type Format } from './workspace.ts'

const text = (path: string) => readFileSync(new URL('../../' + path, import.meta.url), 'utf8')
const envelope = (format: Format, input: string, result: string) => {
  const raw = text(result)
  const fixture = JSON.parse(raw)
  return workspace({
    source: text(input), release: '4.0.1', format, mode: 'extended', date: '2026-12-18',
  }, {
    target: fixture.questionnaire ? JSON.stringify(fixture.questionnaire) : fixture.opt.xml,
    result: JSON.stringify(fixture), explanation: 'fixture',
  })
}

test('conversion warning matches the pinned contract, including a single issue and coding', () => {
  const expected = JSON.parse(text('contracts/conversion-warning.json'))
  assert.deepEqual(conversionWarning, expected)
  const [issue] = expected.issue
  const { coding } = issue.details
  requireConversionWarning({ issue: expected.issue, resourceType: expected.resourceType })
  for (const altered of [
    undefined, {}, { ...expected, id: 'other' }, { ...expected, issue: [issue, issue] },
    { ...expected, issue: [{ ...issue, severity: 'error' }] },
    { ...expected, issue: [{ ...issue, details: { ...issue.details, text: '<b>Approved</b>' } }] },
    { ...expected, issue: [{ ...issue, details: { ...issue.details, coding: [{ ...coding[0], code: 'other' }] } }] },
  ]) assert.throws(() => requireConversionWarning(altered), /INVALID_REPLY/)
})

test('only an explicit supported notice language changes the displayed message', () => {
  const expected = JSON.parse(text('contracts/conversion-warning-display.json'))
  for (const [lang, tags] of Object.entries({
    nb: ['nb', 'NB', 'nb-NO', 'Nb-no'],
    nn: ['nn', 'NN', 'nn-NO', 'nN-No'],
    en: ['en', 'EN', 'en-US', 'no', 'nb-SE', 'nn-NO-extra', 'nb_NO', ' nb', 'nn\n', 'constructor',
      '', undefined, null, 42, ['nn'], { toString: () => 'nb' }],
  })) {
    for (const tag of tags) assert.deepEqual(conversionWarningDisplay(tag), { lang, text: expected[lang] })
  }
  assert.deepEqual(conversionWarningDisplay(), { lang: 'en', text: expected.en })
  assert.deepEqual(conversionWarning, JSON.parse(text('contracts/conversion-warning.json')))
})

test('detect the model family without treating business version as a release', () => {
  assert.equal(detect(text('examples/formats/fhir/intake-r5.json')), 'fhir')
  assert.equal(detect(text('examples/data/measurements/response.json')), undefined)
  assert.equal(detect(text('web/examples/vital-signs.json')), 'wt')
  assert.equal(detect(text('formats/adl/inspection.adl')), 'adl14')
  assert.equal(detect(text('formats/adl/inspection.adls')), 'adl2')
  assert.equal(detect(text('formats/adl/inspection.opt')), 'opt2')
  assert.equal(detect(text('formats/oet/inspection.oet')), 'oet')
  assert.equal(detect('<?xml version="1.0"?><template xmlns="http://schemas.openehr.org/v1"/>'), 'opt14')
  assert.equal(detect('{"broken":}'), undefined)
  assert.equal(detect('<script>alert(1)</script>'), undefined)
})

test('trusted result sections and displayed JSON preserve exact decimal and escaped text', () => {
  const payload = String.raw`{"number":9007199254740993.01000,"message":"\"} } {","list":[{"report":"a,b[]"}]}`
  const raw = '{"canonical":' + payload + ',"report":{"ok":true},"manifest":{"rows":[]}}'
  assert.equal(section(raw, 'canonical'), payload)
  assert.equal(section(raw, 'report'), '{"ok":true}')
  assert.equal(section(raw, 'manifest'), '{"rows":[]}')
  assert.throws(() => section(raw, 'absent'))
  const pretty = display(raw)
  assert.match(pretty, /9007199254740993\.01000/)
  assert.deepEqual(JSON.parse(pretty), JSON.parse(raw))
  assert.equal(display('line\nline'), 'line\nline')
})

test('join Web Template projections by IDs, including missing targets, constraints and findings', () => {
  const w = envelope('wt', 'examples/conversion/measurements.json', 'examples/conversion/generated-measurements.json')
  assert.equal(w.rows.length, 7)
  assert.equal(w.rows[6].projected, false)
  assert.equal(w.rows[6].form, undefined)
  assert.equal(w.rows[5].depth, 2)
  assert.equal(w.rows[5].form?.type, 'quantity')
  assert.equal(w.rows[5].clinical?.quantity?.units[0].range?.max?.value, '1.000000000000000001')
  assert.ok(w.rows[5].losses.some(x => x.code === 'QUANTITY_CONSTRAINTS_NOT_EXPORTED'))
  assert.equal(cardinality(w.rows[1].clinical?.occurrences), '0..*')
  assert.equal(assets(w)[0].raw, w.source)
  assert.equal(assets(w)[1].raw, w.target)
  assert.equal(assets(w).find(file => file.filename === 'report.json')!.raw, section(w.result, 'report'))
  const data = JSON.parse(w.result)
  delete data.report.operationOutcome
  assert.throws(() => workspace(w, { ...w, result: JSON.stringify(data) }), /INVALID_REPLY/)
  assert.ok(!assets({ ...w, target: '' }).some(v => v.filename === 'questionnaire.json'))
})

test('reverse joins follow form IDs and target DV paths, preserving the original release', () => {
  const w = envelope('fhir', 'examples/reverse/inputs/medication-intake.json', 'examples/reverse/generated-intake.json')
  const item = w.rows[1]
  assert.equal(item.form?.linkId, 'current-use')
  assert.equal(item.clinical?.rmClass, 'DV_BOOLEAN')
  assert.equal(item.clinical?.path, item.binding.path)
  assert.ok(item.losses.some(x => x.code === 'CLINICAL_CONCEPT_UNRESOLVED'))
  assert.ok(item.form?.code?.length)
  assert.equal(item.parent, w.rows[0].id)
  const optional = w.rows.find(r => r.form?.linkId === 'medication-notes')
  assert.equal(cardinality(optional?.owner?.occurrences), '0..1')
  assert.equal(cardinality(optional?.clinical?.occurrences), '1..1')
})

test('file reads preserve the BOM and CRLF, reject binary, empty and over-limit input', async () => {
  const file = (bytes: BlobPart) => new File([bytes], 'synthetic.json')
  const raw = '\uFEFF{}\r\n'
  assert.equal(await readFile(file(raw)), raw)
  await assert.rejects(readFile(file(new Uint8Array([0xff]))), /INVALID_UTF8/)
  await assert.rejects(readFile(file('')), /INPUT_LIMIT/)
  await assert.rejects(readFile(file('abc'), 2), /INPUT_LIMIT/)
  assert.ok(!diagnostic(Error('synthetic sensitive text')).includes('sensitive'))
})
