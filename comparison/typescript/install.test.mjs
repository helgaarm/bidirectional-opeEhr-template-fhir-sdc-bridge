// Exercise the real offline runner in a disposable copy of the prepared cache.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { cpSync, mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { after, before, test } from 'node:test'
import { verifyInstall } from './verify.mjs'
import pin from './source.json' with { type: 'json' }
import recorded from '../results/typescript.json' with { type: 'json' }

const here = import.meta.dirname
const cache = resolve(process.env.COMPARISON_CACHE ?? join(here, '../../../bridge-comparison-cache'))
const work = mkdtempSync(join(tmpdir(), 'bridge-reader-'))
const install = join(work, 'typescript')
const parser = join(install, 'node_modules/fast-xml-parser')
const mapper = join(install, pin.directory, 'parser/legacy')
const run = (...flags) => spawnSync(process.execPath,
  ['--experimental-transform-types', ...flags, join(here, 'run.ts'), work], {encoding: 'utf8', timeout: 30000})

after(() => rmSync(work, {recursive: true, force: true}))
before(() => {
  verifyInstall(join(cache, 'typescript'))
  cpSync(join(cache, pin.archive), join(work, pin.archive))
  cpSync(join(cache, 'cases'), join(work, 'cases'), {recursive: true})
  for (const name of ['package.json', 'package-lock.json', pin.directory, 'node_modules']) {
    cpSync(join(cache, 'typescript', name), join(install, name), {recursive: true})
  }
})

function refuse(result, pattern) {
  assert.ifError(result.error)
  assert.equal(result.status, 1, result.stderr)
  assert.equal(result.stdout, '', 'Unexpected report')
  assert.match(result.stderr, pattern)
}

function change(t, file, rewrite) {
  const original = readFileSync(file)
  t.after(() => writeFileSync(file, original))
  writeFileSync(file, rewrite(original.toString()))
}

test('the XML mapper loads the pinned ESM export and reproduces every observed case', () => {
  const result = run()
  assert.ifError(result.error)
  assert.equal(result.status, 0, result.stderr)
  const replay = JSON.parse(result.stdout)
  const observations = report => report.cases.map(({elapsedMs, ...caseData}) => caseData)
  assert.deepEqual(replay.xmlParserImport, recorded.xmlParserImport)
  assert.deepEqual(replay.dependencies, recorded.dependencies)
  assert.deepEqual(observations(replay), observations(recorded))
})

test('neither bootstrap nor replay accepts an old lock', t => {
  change(t, join(install, 'package-lock.json'), data => data.replaceAll('5.12.1', '5.11.2'))
  refuse(run(), /Stale npm lock/)
  refuse(spawnSync('bash', [join(here, 'prepare.sh'), work], {
    env: {...process.env, npm_config_offline: 'true'}, encoding: 'utf8', timeout: 30000
  }), /Stale installation/)
})

test('old package in a current installation', t => {
  change(t, join(parser, 'package.json'), data => data.replace('5.12.1', '5.11.2'))
  refuse(run(), /npm tree mismatch/)
})

test('changed parser contents under unchanged package metadata', t => {
  change(t, join(parser, 'src/validator.js'), data => data + '\n')
  refuse(run(), /npm tree mismatch/)
})

test('shadow package nested beside the importing mapper', t => {
  const nested = join(mapper, 'node_modules')
  mkdirSync(nested)
  t.after(() => rmSync(nested, {recursive: true}))
  cpSync(parser, join(nested, 'fast-xml-parser'), {recursive: true})
  refuse(run(), /Ehrtslib tree mismatch/)
})

test('link in place of an extracted source file', t => {
  const file = join(mapper, 'xml_aom_mapper.ts')
  const original = readFileSync(file)
  rmSync(file)
  symlinkSync(join(cache, 'typescript', pin.directory, 'parser/legacy/xml_aom_mapper.ts'), file)
  t.after(() => {
    rmSync(file)
    writeFileSync(file, original)
  })
  refuse(run(), /Expected a regular file/)
})

test('alternate resolution on an otherwise pristine install', () => {
  refuse(run('--conditions=types'), /Unexpected XML parser resolution/)
})
