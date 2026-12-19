// Offline evidence regression check. Unexpected native acceptances are reported as findings.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'

const local = file => new URL(file, import.meta.url)
const manifest = readFileSync(local('../fixtures/manifest.json'))
const { cases } = JSON.parse(manifest)
const report = JSON.parse(readFileSync(process.argv[2] ?? local('../results/typescript.json')))
assert.equal(report.runner, 'typescript')
const pin = JSON.parse(readFileSync(local('source.json')))
const lock = readFileSync(local('package-lock.json'))
assert.equal(report.library, pin.name)
assert.equal(report.version, pin.version)
assert.equal(report.archiveSha256, pin.sha256)
assert.equal(report.sourceRevision, pin.sourceRevision)
assert.equal(report.lockSha256, createHash('sha256').update(lock).digest('hex'))
assert.deepEqual(report.dependencies, Object.entries(JSON.parse(lock).packages)
  .filter(([path]) => path)
  .map(([path, {version, license, integrity}]) => ({
    name: path.slice('node_modules/'.length), version, license, integrity
  })))
assert.deepEqual(report.xmlParserImport, {
  from: pin.directory + '/parser/legacy/xml_aom_mapper.ts',
  to: 'node_modules/fast-xml-parser/src/fxp.js'
})
assert.equal(report.fixtureManifestSha256, createHash('sha256').update(manifest).digest('hex'))
assert.deepEqual(report.cases.map(c => c.id), cases.map(c => c.id))

const falseAccepts = []
let checked = 0
for (const [index, fixture] of cases.entries()) {
  const { id, sha256, expect } = fixture
  const { inputSha256, observed, native, guard, webTemplateStatus } = report.cases[index]
  assert.equal(inputSha256, sha256)
  if (id === '10-doctype') {
    assert.equal(guard.status, 'rejected')
    assert.equal(native.status, 'not-run')
    continue
  }
  assert.equal(guard.status, 'accepted')
  if (expect.parse === 'rejected') {
    assert(['accepted', 'rejected'].includes(native.status), id)
    if (native.status === 'accepted') falseAccepts.push(id)
    continue
  }
  assert.equal(native.status, 'accepted')
  assert.equal(observed.templateId, expect.templateId)
  assert.equal(observed.rootRmType, expect.rootRmType)
  for (const node of expect.nodes) {
    const matches = observed.nodes.filter(o => o.path === node.path)
    assert.equal(matches.length, 1, id + ' ' + node.path)
    for (const [key, value] of Object.entries(node)) {
      assert.deepEqual(matches[0][key], value, id + ' ' + node.path + ' ' + key)
    }
    checked++
  }

  // Independently inspect the collapsed WT leaf, avoiding the first-unit magnitude shortcut.
  assert.equal(webTemplateStatus, 'generated')
  const wt = observed.webTemplate
  assert.equal(wt.templateId, expect.templateId)
  const element = expect.nodes.find(n => n.rmType === 'ELEMENT')
  const leaf = wt.nodes.find(n => n.nodeId === element.nodeId)
  assert.deepEqual([leaf.min, leaf.max], [element.min, element.max])
  const quantity = expect.nodes.find(n => n.units)
  if (quantity) {
    assert.equal(leaf.rmType, 'DV_QUANTITY')
    assert.deepEqual(leaf.units, quantity.units.map(u => ({
      unit: u.unit,
      validation: {
        range: {min: u.min, minOp: u.minInclusive ? '>=' : '>', max: u.max, maxOp: u.maxInclusive ? '<=' : '<'},
        precision: {min: u.precision, minOp: '>=', max: u.precision, maxOp: '<='}
      }
    })))
  } else {
    assert.equal(leaf.rmType, 'DV_CODED_TEXT')
    assert.deepEqual(leaf.codes, expect.nodes.find(n => n.codes).codes)
    assert.equal(leaf.terminology, 'local')
  }
  const event = expect.nodes.find(n => n.rmType === 'EVENT')
  if (event.max !== 1) {
    const repeated = wt.nodes.find(n => n.rmType === 'EVENT')
    assert.deepEqual([repeated.min, repeated.max], [event.min, event.max])
  }
}
console.log('Matched selected source-model nodes and checked corresponding WT leaves.', checked, 'source nodes.')
console.log('Invalid fixtures accepted by the library:', falseAccepts.join(', ') || 'none')
