// Probe a fixed public ADL 1.4 snapshot. Print aggregate findings only. No term export.
import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { createHash } from "node:crypto"
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join, resolve } from "node:path"
import { pathToFileURL } from "node:url"
import pin from "../../comparison/typescript/source.json" with { type: "json" }
import lock from "../../contracts/typescript/package-lock.json" with { type: "json" }

const root = resolve(import.meta.dirname, "../..")
const cache = process.env.COMPARISON_CACHE || resolve(root, "../bridge-comparison-cache")
const compiler = join(root, "contracts/typescript/node_modules/typescript")
const hash = bytes => createHash("sha256").update(bytes).digest("hex")
const archive = readFileSync(join(cache, pin.archive))
assert.equal(hash(archive), pin.sha256)
assert.equal(JSON.parse(readFileSync(join(compiler, "package.json"))).version,
  lock.packages["node_modules/typescript"].version)
const work = mkdtempSync(join(tmpdir(), "bridge-norwegian-"))
try {
  writeFileSync(join(work, "snapshot.tgz"), archive)
  const options = { cwd: work, timeout: 60_000, stdio: "ignore" }
  execFileSync("tar", ["--no-same-owner", "-xzf", "snapshot.tgz"], options)
  execFileSync(process.execPath, [join(compiler, "bin/tsc"), "--noCheck", "--target", "es2022", "--module", "esnext",
    "--moduleResolution", "bundler", "--rewriteRelativeImportExtensions", "--outDir", "build",
    join(pin.directory, "parser/parse_adl.ts")], options)
  const { parseAdl } = await import(pathToFileURL(join(work, "build/parser/parse_adl.js")).href)
  const sample = readFileSync(join(work, pin.directory, "test_data/adl14/openEHR-EHR-CLUSTER.range_of_motion.v1.adl"))
  assert.equal(hash(sample), "e26d2601ec8ce55bdaf98a398a9e438c1d9b5fc2b7b5c7762ba72158f3776608")
  const result = parseAdl(new TextDecoder("utf8", { fatal: true }).decode(sample))
  assert.equal(result.convertedFrom14, true)
  assert.equal(result.errors.length, 0)
  assert.equal(result.warnings.length, 4)
  const model = result.archetype
  assert.equal(model.archetype_id.value, "openEHR-EHR-CLUSTER.range_of_motion.v1.0.0")
  assert.equal(model.description.other_details.revision, "1.0.2")
  const terms = model.ontology.term_definitions
  assert.deepEqual(Object.keys(terms).sort(), ["de", "en", "nb"])
  assert.equal(Object.keys(terms.en).length, 47)
  assert.deepEqual(Object.keys(terms.en).sort(), Object.keys(terms.nb).sort())
  assert.ok(Object.values(terms.nb).every(t => typeof t.text === "string" && t.text.trim().length))
  console.log("Public ADL 1.4 snapshot: 47 English and Bokmål term IDs agree, no Nynorsk, four parser warnings.")
} finally {
  rmSync(work, { recursive: true, force: true })
}
