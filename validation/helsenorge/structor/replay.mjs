// Optional developer-only probe. Never build a user upload or a mutable checkout.
import assert from "node:assert/strict"
import { execFileSync } from "node:child_process"
import { createHash } from "node:crypto"
import { mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join, resolve } from "node:path"

const revision = "d177a787cb1dd718094296f07e85e97526e3f55a"
const archiveHash = "8b55805a90e6d7abe0f4644015d90a5234d4f5b3c8806ab210ff8b6ff413a853"
const fixtures = resolve(import.meta.dirname, "../../../examples/helsenorge/authoring")
const cache = process.env.POC_CACHE || resolve(import.meta.dirname, "../../../.cache/hl7")
const archive = readFileSync(join(cache, "structor-d177a78.tar.gz"))
assert.equal(createHash("sha256").update(archive).digest("hex"), archiveHash, "Structor archive mismatch")
const modules = join(import.meta.dirname, "node_modules")
const vite = import.meta.resolve("vite")
assert(vite.startsWith(new URL("./node_modules/vite/", import.meta.url).href), "Expected local mapper tools")
const { build } = await import(vite)
const root = mkdtempSync(join(tmpdir(), "bridge-structor-"))
try {
  writeFileSync(join(root, "verified.tar.gz"), archive)
  execFileSync("tar", ["-xzf", "verified.tar.gz", "--strip-components=2", "--no-same-owner",
    "structor-" + revision + "/web/src"], { cwd: root, timeout: 45000 })
  symlinkSync(modules, join(root, "node_modules"), "dir")
  writeFileSync(join(root, "entry.ts"),
    'export {mapToTreeState} from "./src/helpers/FhirToTreeStateMapper"\n' +
    'export {generateQuestionnaire} from "./src/helpers/generateQuestionnaire"\n')
  const [bundle] = await build({
    root, configFile: false, publicDir: false, envDir: false, logLevel: "error",
    resolve: { alias: { src: join(root, "src") } },
    define: { "process.env.NODE_ENV": '"production"' },
    build: { write: false, lib: { entry: join(root, "entry.ts"), formats: ["es"] },
      rolldownOptions: { output: { codeSplitting: false } }, minify: false },
  })
  const entry = bundle.output.find(file => file.isEntry)
  assert.deepEqual(entry.imports, [])
  assert.deepEqual(entry.dynamicImports, [])
  // Reject dependencies resolved from another installation before executing the bundle.
  const allowed = ["@helsenorge/core-utils", "@lexical", "lexical", "immer", "prismjs"]
    .map(name => join(modules, name) + "/")
  assert(entry.moduleIds.every(id => id === "\0rolldown/runtime.js" || id === join(root, "entry.ts") ||
    id.startsWith(join(root, "src") + "/") || allowed.some(prefix => id.startsWith(prefix))),
    "Unexpected mapper dependency")
  const { mapToTreeState, generateQuestionnaire } =
    await import("data:text/javascript;base64," + Buffer.from(entry.code).toString("base64"))
  for (const name of ["short", "regional", "versions", "collision", "distinct"]) {
    const input = JSON.parse(readFileSync(join(fixtures, name + "-input.json")))
    const expected = readFileSync(join(fixtures, name + "-output.json"), "utf8")
    const render = form => JSON.stringify(JSON.parse(generateQuestionnaire(mapToTreeState(form))))
    if (name === "short") assert.equal(render(structuredClone(input.entry[0].resource)), expected)
    assert.equal(render(input), expected)
    console.log(name, "matched")
  }
  console.log("Six Structor mapper results reproduced at", revision)
} finally {
  rmSync(root, { recursive: true, force: true })
}
