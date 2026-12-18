// Independent, offline parser check for the two synthetic snapshots only.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import pin from '../../comparison/typescript/source.json' with { type: 'json' }
import lock from '../../contracts/typescript/package-lock.json' with { type: 'json' }

const here = import.meta.dirname
const root = resolve(here, '../..')
const cache = process.env.COMPARISON_CACHE ?? resolve(root, '../bridge-comparison-cache')
const compiler = join(root, 'contracts/typescript/node_modules/typescript')
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const load = file => JSON.parse(readFileSync(file, 'utf8'))

async function build(work) {
  assert.equal(process.versions.node.split('.')[0], '24')
  assert.equal(load(join(compiler, 'package.json')).version, lock.packages['node_modules/typescript'].version)
  const input = readFileSync(join(cache, pin.archive))
  assert.equal(digest(input), pin.sha256)
  writeFileSync(join(work, 'library.tar.gz'), input)
  execFileSync('tar', ['--no-same-owner', '-xzf', 'library.tar.gz'], { cwd: work, timeout: 60000, stdio: 'ignore' })
  // Node's built-in TS transform retains type-only imports in this parser. Use the locked compiler.
  execFileSync(process.execPath, [join(compiler, 'bin/tsc'), '--noCheck', '--target', 'es2022',
    '--module', 'esnext', '--moduleResolution', 'bundler', '--rewriteRelativeImportExtensions',
    '--outDir', 'compiled', join(pin.directory, 'parser/adl2_parser.ts')], { cwd: work, timeout: 60000, stdio: 'ignore' })
  const file = name => pathToFileURL(join(work, 'compiled/parser', name)).href
  const { ADL2Parser } = await import(file('adl2_parser.js'))
  const { ADL2Tokenizer } = await import(file('adl2_tokenizer.js'))
  return text => new ADL2Parser(new ADL2Tokenizer(text).tokenize()).parse()
}

function interval(actual, expected) {
  assert.equal(actual.lower, expected.min)
  assert.equal(actual.upper_unbounded ? null : actual.upper, expected.max)
}

function check(parse, name, source) {
  const examples = join(root, 'examples/reverse')
  const envelope = load(join(examples, `generated-${name}.json`))
  const report = load(join(here, `${name}.json`))
  const bytes = readFileSync(join(here, `${name}.adls`))
  assert.equal(digest(bytes), report.adlSha256)
  const adl = new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  const { kind, archetype, errors, warnings } = parse(adl)
  assert.equal(kind, 'archetype')
  assert.equal(errors.length + warnings.length, 0)
  assert.equal(archetype.archetype_id.value, report.archetypeId)
  assert.equal(archetype.adl_version, report.adlVersion)
  assert.equal(archetype.rm_release, report.rmRelease)
  assert.equal(archetype.description.lifecycle_state.code_string, 'unmanaged')
  const meta = archetype.description.other_details
  assert.equal(meta.status, 'draft')
  assert.equal(meta.source_sha256, digest(readFileSync(join(examples, 'inputs', source))))
  assert.equal(meta.canonical_sha256, envelope.report.canonicalSha256)
  assert.equal(meta.opt_sha256, digest(envelope.opt.xml))
  const language = archetype.original_language.code_string
  assert.equal(language, envelope.canonical.metadata.language)
  const terms = archetype.ontology.term_definitions[language]
  const nodes = envelope.canonical.clinical.nodes
  const nested = n => nodes.filter(c => c.parentId === n.id).sort((a, b) => a.order - b.order)
  let count = 0
  function visit(o, n) {
    assert.equal(o.rm_type_name, n.rmClass)
    assert.equal(o.node_id, 'id' + ++count)
    if (n.rmClass !== 'EVALUATION') interval(o.occurrences, n.occurrences)
    if (n.labels) {
      assert.equal(terms[o.node_id].text, n.labels[0].text)
      assert.equal(terms[o.node_id].description, 'OPT 1.4 ' + n.nodeId)
    }
    const children = nested(n)
    assert.equal(o.attributes?.length ?? 0, children.length ? 1 : 0)
    if (!children.length) return
    const [edge] = o.attributes
    assert.equal(edge.children.length, children.length)
    children.forEach((child, i) => {
      assert.equal(edge.rm_attribute_name, child.attribute)
      interval(edge.existence, child.existence)
      assert.equal(Boolean(edge.cardinality), Boolean(child.cardinality))
      if (edge.cardinality) {
        interval(edge.cardinality.interval, child.cardinality)
        assert.equal(edge.cardinality.is_ordered, child.cardinality.ordered)
        assert.equal(edge.cardinality.is_unique ?? false, child.cardinality.unique)
      }
      visit(edge.children[i], child)
    })
  }
  visit(archetype.definition, nodes.find(n => n.rmClass === 'EVALUATION'))
  assert.equal(count, nodes.length - 1)
  assert.equal(count, report.objectsChecked)
  assert.equal(Object.keys(terms).length, report.termsChecked)
  console.log(`${name} passed Ehrtslib ${pin.version} readback for ${count} objects and ${report.termsChecked} terms.`)
}

const work = mkdtempSync(join(tmpdir(), 'bridge-adl-'))
try {
  const parse = await build(work)
  check(parse, 'intake', 'medication-intake.json')
  check(parse, 'complex', 'intake-constraints.json')
} finally {
  rmSync(work, { recursive: true, force: true })
}
