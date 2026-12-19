// Optional second parser for fixed synthetic files. Launched by check.py in an empty temporary build.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import pin from '../../comparison/typescript/source.json' with { type: 'json' }
import lock from '../../contracts/typescript/package-lock.json' with { type: 'json' }

const [work, cache] = process.argv.slice(2)
const samples = JSON.parse(readFileSync(0, 'utf8'))
const root = resolve(import.meta.dirname, '../..')
const compiler = join(root, 'contracts/typescript/node_modules/typescript')
const archive = readFileSync(join(cache, pin.archive))
assert.equal(createHash('sha256').update(archive).digest('hex'), pin.sha256)
assert.equal(process.versions.node.split('.')[0], '24')
assert.equal(JSON.parse(readFileSync(join(compiler, 'package.json'), 'utf8')).version,
  lock.packages['node_modules/typescript'].version)
writeFileSync(join(work, 'library.tar.gz'), archive)
const opts = { cwd: work, timeout: 60000, stdio: 'ignore' }
execFileSync('tar', ['--no-same-owner', '-xzf', 'library.tar.gz'], opts)
execFileSync(process.execPath, [join(compiler, 'bin/tsc'), '--noCheck', '--target', 'es2022', '--module', 'esnext',
  '--moduleResolution', 'bundler', '--rewriteRelativeImportExtensions', '--outDir', 'compiled',
  join(pin.directory, 'parser/parse_adl.ts')], opts)
const { parseAdl } = await import(pathToFileURL(join(work, 'compiled/parser/parse_adl.js')).href)

function bounds(actual, expected) {
  assert.equal(actual.lower, expected.min)
  assert.equal(actual.upper_unbounded ? null : actual.upper, expected.max)
}

function compare(format, filename) {
  const input = readFileSync(filename)
  const aom = parseAdl(new TextDecoder('utf-8', { fatal: true }).decode(input))
  const { canonical, excluded, blocked } = samples[filename]
  assert.deepEqual(excluded, [])
  assert.equal(blocked, false)
  assert.equal(aom.errors.length, 0)
  assert.equal(aom.kind, format === 'opt2' ? 'operational_template' : 'archetype')
  assert.equal(aom.convertedFrom14, format === 'adl14')
  // A section parse warning cannot count as OPT2 validation, even when every node matches.
  if (format === 'opt2') {
    assert.equal(aom.warnings.length, 1)
    assert.match(aom.warnings[0], /^component_terminologies section parse error:/)
  } else {
    assert.equal(aom.warnings.length, format === 'adl14' ? 3 : 0)
    assert.deepEqual(aom.warnings, aom.conversionWarnings)
  }
  const a = aom.archetype ?? aom.operationalTemplate
  const id = canonical.sources[0].artifactId
  assert.equal(a.archetype_id.value, format === 'adl14' ? id + '.0.0' : id)
  const nodes = canonical.clinical.nodes
  let count = 0, labels = 0
  function walk(object, parent) {
    const node = nodes[count++]
    assert.equal(node.parentId, parent)
    assert.equal(node.rmClass, object.rm_type_name)
    assert.equal(node.nodeId, object.node_id)
    if (parent) bounds(object.occurrences, node.occurrences)
    for (const label of node.labels ?? []) {
      assert.equal(a.ontology.term_definitions[label.language][node.nodeId].text, label.text)
      labels++
    }
    for (const attr of object.attributes ?? []) {
      for (const child of attr.children) {
        const edge = nodes[count]
        assert.equal(edge.attribute, attr.rm_attribute_name)
        bounds(attr.existence, edge.existence)
        assert.equal(Boolean(attr.cardinality), Boolean(edge.cardinality))
        if (attr.cardinality) {
          bounds(attr.cardinality.interval, edge.cardinality)
          assert.equal(attr.cardinality.is_ordered, edge.cardinality.ordered)
          assert.equal(attr.cardinality.is_unique ?? false, edge.cardinality.unique)
        }
        walk(child, node.id)
      }
    }
  }
  walk(a.definition, undefined)
  assert.equal(count, nodes.length)
  assert.equal(labels, Object.values(a.ontology.term_definitions).reduce((n, map) => n + Object.keys(map).length, 0))
  console.log(filename + ' matched ' + count + ' objects and ' + labels + ' labels with ' + aom.warnings.length +
    (aom.warnings.length === 1 ? ' warning.' : ' warnings.'))
}
compare('adl14', 'formats/adl/inspection.adl')
compare('adl2', 'formats/adl/inspection.adls')
compare('opt2', 'formats/adl/inspection.opt')
compare('adl2', 'validation/archetype/intake.adls')
compare('adl2', 'validation/archetype/complex.adls')
