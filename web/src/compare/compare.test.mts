import { createHash } from 'node:crypto'
import { deepEqual, equal, ok, rejects } from 'node:assert/strict'
import { test } from 'node:test'
import { compare, returnCommand, type Trip } from './compare.ts'

const sha = (source: string) => createHash('sha256').update(source).digest('hex')
const opt = '<template/>'
const version = '4.0.1'
const release = { format: 'FHIR-Questionnaire', version }
const request = { release: version, mode: 'extended', date: '2026-12-18', formats: true } as const
const projected = { disposition: 'projected' }

// These are small synthetic adapter results, not valid OPTs or approved mappings.
function formCase() {
  const source = `{"item":[
    {"linkId":"a","type":"group","text":"Same","item":[
      {"linkId":"b","type":"decimal","text":"Same","initial":[{"valueDecimal":9007199254740993.00}]},
      {"linkId":"c","type":"string","text":"Same","enableWhen":[{"question":"b","answerDecimal":0.100}]}
    ]},
    {"linkId":"d","type":"text","text":"Same","code":[{"code":"x"}]}
  ]}`
  const target = `{"item":[
    {"linkId":"new-d","type":"text","text":"Same","code":[{"code":"y"}]},
    {"linkId":"new-a","type":"group","text":"Same"},
    {"linkId":"new-b","type":"decimal","text":"Same","initial":[{"valueDecimal":9007199254740993.0}]},
    {"linkId":"e","type":"text","text":"Same"}
  ]}`
  const first = {
    report: { id: 'first', status: 'review', source: { ...release, sha256: sha(source) } },
    opt: { sha256: sha(opt) },
    manifest: { items: [
      { ...projected, pointer: '/item/0', linkId: 'a', path: '/root' },
      { ...projected, pointer: '/item/0/item/0', linkId: 'b', path: '/one/value' },
      { disposition: 'metadata-only', pointer: '/item/0/item/1', linkId: 'c' },
      { ...projected, pointer: '/item/1', linkId: 'd', path: '/two/value' },
    ] },
  }
  const second = {
    report: { id: 'second', status: 'review', source: { sha256: sha(opt) }, target: { ...release, sha256: sha(target) } },
    manifest: { nodes: [
      { ...projected, path: '/root', linkId: 'new-a' },
      { ...projected, path: '/one', linkId: 'new-b' },
      { ...projected, path: '/one/value', linkId: 'new-b' },
      { ...projected, path: '/two/value', linkId: 'new-d' },
      { ...projected, path: '/extra/value', linkId: 'e' },
    ] },
  }
  const trip: Trip = { ...request, format: 'fhir', source, result: JSON.stringify(first), target: opt }
  return { trip, second, back: { target, result: JSON.stringify(second) } }
}

test('only the verified intermediate and conversion options enter a fresh request', () => {
  const { trip } = formCase()
  deepEqual(returnCommand(trip), { op: 'convert', format: 'opt14', source: opt, release: version,
    mode: 'extended', date: request.date })
  equal(returnCommand({ ...trip, formats: false }), null)
  equal(returnCommand({ ...trip, target: '' }), null)
  equal(returnCommand({ ...trip, release: '5.0.0' })?.release, '5.0.0')
  equal(returnCommand({ ...trip, format: 'wt', formats: false, release: '5.0.0' })?.release, '4.0.1')
})

test('identical captions do not align nodes, numeric scale and all digits survive', async () => {
  const { trip, back } = formCase()
  const { counts, pairs, clinicalEquivalence } = await compare(trip, back)
  deepEqual(counts, { source: 4, returned: 4, aligned: 3, sourceOnly: 1, returnOnly: 1 })
  equal(clinicalEquivalence, 'not-assessed')
  equal(pairs[0].returned?.id, 'new-a')
  ok(pairs[0].differences.some(x => x.field === 'order'))
  ok(pairs[1].differences.some(x => x.field === 'parent'))
  deepEqual(pairs[1].differences.find(x => x.field === 'initial'), {
    field: 'initial', dimension: 'Behaviour',
    before: '[{"valueDecimal": 9007199254740993.00}]', after: '[{"valueDecimal": 9007199254740993.0}]',
  })
  equal(pairs[2].status, 'source only')
  ok(pairs[2].differences.some(x => x.field === 'enableWhen' && x.after === null))
  ok(pairs[3].differences.some(x => x.field === 'code' && x.dimension === 'Terminology'))
  equal(pairs[4].status, 'return only')
})

test('no comparison for stale inputs, duplicate paths, many-to-one matches or blocked output', async () => {
  const { trip, back, second } = formCase()
  await rejects(compare({ ...trip, source: trip.source + ' ' }, back))
  await rejects(compare({ ...trip, target: trip.target + ' ' }, back))
  await rejects(compare(trip, { ...back, target: back.target + ' ' }))
  await rejects(compare(trip, { ...back, target: '' }))
  const nodes = second.manifest.nodes
  nodes.push(nodes[0])
  await rejects(compare(trip, { ...back, result: JSON.stringify(second) }))
  nodes.pop()
  nodes[3].linkId = 'new-b'
  await rejects(compare(trip, { ...back, result: JSON.stringify(second) }))
})

test('clinical owner and value can share a link without collapsing distinct roles', async () => {
  const target = '{"item":[{"linkId":"q","type":"boolean"}]}'
  const source = 'synthetic'
  const metadata = { language: 'en', title: [{ language: 'en', text: 'Example' }] }
  const first = {
    report: { id: 'forward', status: 'review', source: { sha256: sha(source) }, target: { ...release, sha256: sha(target) } },
    canonical: { sources: [{ artifactId: 'example' }], metadata, clinical: { nodes: [
      { id: 'element', rmClass: 'ELEMENT' },
      { id: 'value', rmClass: 'DV_BOOLEAN', parentId: 'element', occurrences: { min: 1, max: 1 } },
    ] } },
    manifest: { nodes: [
      { ...projected, sourceId: 'element', linkId: 'q' }, { ...projected, sourceId: 'value', linkId: 'q' },
    ] },
  }
  const second = {
    report: { id: 'reverse', status: 'review', source: { ...release, sha256: sha(target) }, target: { version: 'XML-v1' } },
    opt: { sha256: sha(opt), templateId: 'draft' },
    canonical: { metadata, clinical: { nodes: [
      { id: 'owner', rmClass: 'ELEMENT', occurrences: { min: 0, max: 1 } },
      { id: 'answer', rmClass: 'DV_BOOLEAN', attribute: 'value', path: '/a/value', parentId: 'owner',
        occurrences: { min: 1, max: 1 } },
    ] } },
    manifest: { items: [{ ...projected, linkId: 'q', path: '/a/value', targetId: 'answer' }] },
  }
  const trip = { ...request, format: 'adl14', source, target, result: JSON.stringify(first) }
  const back = { result: JSON.stringify(second), target: opt }
  const { pairs } = await compare(trip, back)
  equal(pairs[0].returned?.id, 'owner')
  equal(pairs[1].returned?.id, 'answer')
  ok(!pairs[1].differences.some(x => x.field === 'parent'))

  first.canonical.clinical.nodes.shift()
  delete first.canonical.clinical.nodes[0].parentId
  first.manifest.nodes.shift()
  const wt = await compare({ ...trip, format: 'wt', result: JSON.stringify(first) }, back)
  equal(wt.counts.returnOnly, 1)
  deepEqual(wt.pairs[0].differences.find(x => x.field === 'answerOccurrences'), {
    field: 'answerOccurrences', dimension: 'Constraints', before: '{"max": 1, "min": 1}', after: '{"max": 1, "min": 0}',
  })
})
