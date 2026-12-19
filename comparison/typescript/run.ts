import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { lstatSync, readFileSync, readdirSync } from 'node:fs'
import { registerHooks } from 'node:module'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { inspectModel, inspectWebTemplate } from './projection.ts'
import pin from './source.json' with { type: 'json' }
import { verifyInstall } from './verify.mjs'

type Fixture = {id: string, file: string, sha256: string}
const here = import.meta.dirname
const cache = resolve(process.argv[2] ?? process.env.COMPARISON_CACHE ?? join(here, '../../../bridge-comparison-cache'))
const install = join(cache, 'typescript')
const sha256 = (data: Uint8Array) => createHash('sha256').update(data).digest('hex')
const { lockSha256, dependencies } = verifyInstall(install)

// Check the real ESM import from the XML mapper. CommonJS require.resolve
// would check a different export and resolving from this checkout misses the cache.
const entry = (file: string) => pathToFileURL(join(install, file)).href
const mapper = join(pin.directory, 'parser/legacy/xml_aom_mapper.ts')
const parser = 'node_modules/fast-xml-parser/src/fxp.js'
let xmlParserImport
const hooks = registerHooks({
  resolve(specifier, context, nextResolve) {
    const result = nextResolve(specifier, context)
    if (specifier === 'fast-xml-parser') {
      assert.equal(context.parentURL, entry(mapper), 'Unexpected XML parser consumer')
      assert.equal(result.url, entry(parser), 'Unexpected XML parser resolution')
      xmlParserImport = { from: mapper, to: parser }
    }
    return result
  }
})
const { parseOptXml } = await import(entry(join(pin.directory, 'parser/legacy/opt_xml_parser.ts')))
const { buildWebTemplate } = await import(entry(join(pin.directory, 'serialization/simplified/web_template_builder.ts')))
hooks.deregister()
assert(xmlParserImport, 'Missing XML parser import')

function run({id, file, sha256: expected}: Fixture) {
  assert.match(id, /^\d{2}-[a-z-]+$/)
  assert.equal(file, id + '.opt')
  const path = join(cache, 'cases', file)
  const stat = lstatSync(path)
  assert(stat.isFile() && stat.size <= 1_048_576, 'Expected a small fixture file')
  const bytes = readFileSync(path)
  const inputSha256 = sha256(bytes)
  assert.equal(inputSha256, expected, 'Fixture differs from manifest')
  const xml = new TextDecoder('utf-8', {fatal: true}).decode(bytes)
  const start = performance.now()
  const result = (fields: object) => ({
    id, inputSha256, ...fields, elapsedMs: Number((performance.now() - start).toFixed(3))
  })
  // A conservative fixture-only gate. No normalization or independent XML validation.
  if (/<!\s*(?:DOCTYPE|ENTITY)\b|\0/i.test(xml)) {
    return result({
      guard: {status: 'rejected', reason: 'DTD, entity declaration or NUL'},
      native: {status: 'not-run', diagnostics: []}, observed: {nodes: []},
      limitations: ['No native parser safety result']
    })
  }

  const guard = {status: 'accepted'}
  let parsed
  try {
    parsed = parseOptXml(xml)
  } catch (error) {
    const rejection = error instanceof Error &&
      /^(Expected root|OPT missing|OPT definition root)/.test(error.message)
    return result({guard, native: {
      status: rejection ? 'rejected' : 'error',
      diagnostics: [rejection ? 'OPT_STRUCTURE_REJECTED' : 'PARSER_EXCEPTION']
    }, observed: {nodes: []}, limitations: ['No operational template returned']})
  }
  const diagnostics = parsed.warnings.map((message: string) =>
    message.startsWith('OPT concept metadata') ? 'CONCEPT_METADATA_WARNING' : 'OTHER_NATIVE_WARNING')
  const native = {status: 'accepted', diagnostics}
  const model = parsed.operationalTemplate
  const observed = inspectModel(model)
  const limitations = ['Selected branches only. Native acceptance does not establish XML or XSD validity.']
  if (observed.slots.length) limitations.push('Slot assertions counted only, without evaluating them.')
  let wt
  try {
    wt = buildWebTemplate(model, {cdrProfile: 'ehrbase'})
  } catch {
    return result({guard, native, observed, webTemplateStatus: 'error',
      limitations: [...limitations, 'WT_GENERATION_EXCEPTION']})
  }
  return result({guard, native, observed: {...observed, webTemplate: inspectWebTemplate(wt)},
    webTemplateStatus: 'generated', limitations})
}

const manifest = readFileSync(join(here, '../fixtures/manifest.json'))
const fixtures = JSON.parse(manifest.toString('utf8'))
assert.equal(fixtures.schemaVersion, 1)
const files = readdirSync(join(cache, 'cases')).filter(f => f.endsWith('.opt')).sort()
assert(files.length > 0, 'The comparison requires fixtures')
assert.deepEqual(files, fixtures.cases.map((f: Fixture) => f.file), 'Fixture inventory mismatch')
const cases = fixtures.cases.map(run)
const report = {
  runner: 'typescript', library: pin.name, version: pin.version, sourceRevision: pin.sourceRevision,
  archiveSha256: pin.sha256, license: pin.license, lockSha256, xmlParserImport,
  runtime: 'Node.js ' + process.version + ' ' + process.platform + '/' + process.arch,
  fixtureManifestSha256: sha256(manifest), cases, dependencies,
  processMaxRssKiB: process.resourceUsage().maxRSS
}
process.stdout.write(JSON.stringify(report, null, 2) + '\n')
