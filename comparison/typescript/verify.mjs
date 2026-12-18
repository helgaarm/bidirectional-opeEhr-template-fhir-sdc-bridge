// Verify both the acquired inputs and the files Node can load from this private cache.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { lstatSync, readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import pin from './source.json' with { type: 'json' }
import lock from './package-lock.json' with { type: 'json' }

function digest(path) {
  assert(lstatSync(path).isFile(), 'Expected a regular file')
  return createHash('sha256').update(readFileSync(path)).digest('hex')
}

// Hash relative paths and file contents, ignoring timestamps and npm's generated metadata.
export function treeDigest(root, npm = false) {
  const files = []
  function visit(dir) {
    const path = join(root, dir)
    assert(lstatSync(path).isDirectory(), 'Expected a regular directory')
    for (const name of readdirSync(path)) {
      if (npm && !dir && ['.bin', '.package-lock.json'].includes(name)) continue
      const file = join(dir, name)
      if (lstatSync(join(root, file)).isDirectory()) visit(file)
      else files.push(file)
    }
  }
  visit('')
  const hash = createHash('sha256')
  for (const file of files.sort()) hash.update(file + '\0' + digest(join(root, file)) + '\n')
  return hash.digest('hex')
}

export function verifyInstall(install) {
  assert.equal(process.versions.node.split('.')[0], '24', 'Use Node.js 24')
  assert(lstatSync(install).isDirectory(), 'Expected a private installation directory')
  assert.equal(digest(join(install, '..', pin.archive)), pin.sha256, 'Source archive mismatch')
  const lockSha256 = digest(join(import.meta.dirname, 'package-lock.json'))
  assert.equal(digest(join(install, 'package-lock.json')), lockSha256, 'Stale npm lock')
  assert.equal(digest(join(install, 'package.json')), digest(join(import.meta.dirname, 'package.json')),
    'Stale npm manifest')

  // A valid archive and top-level lock do not rule out a shadowing nested package
  // or a partial update leaving old parser code with a current package.json.
  assert.equal(treeDigest(join(install, pin.directory)),
    '43e2e1961cf24becb2d5859b446dd9a20f383ab1b1f66589387441fa9dd3ff22', 'Ehrtslib tree mismatch')
  assert.equal(treeDigest(join(install, 'node_modules'), true),
    '015d1125d501048b291b4533ae87e710cc313ab1bd4b38fc8a8efa4a8367cad4', 'npm tree mismatch')

  const dependencies = Object.entries(lock.packages).flatMap(([path, entry]) => {
    if (!path) return []
    const installed = JSON.parse(readFileSync(join(install, path, 'package.json'), 'utf8'))
    assert.equal(path, 'node_modules/' + installed.name, 'Installed name differs from lock')
    assert.equal(installed.version, entry.version, 'Installed version differs from lock')
    return [{name: installed.name, version: entry.version, license: entry.license, integrity: entry.integrity}]
  })
  return {lockSha256, dependencies}
}

if (process.argv[1] === import.meta.filename) verifyInstall(process.argv[2])
