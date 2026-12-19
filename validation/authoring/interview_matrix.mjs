// Offline contract check, independent of the HTTP worker and browser layout.
import { execFileSync, spawn } from "node:child_process"
import { createHash } from "node:crypto"
import { readFileSync } from "node:fs"
import { delimiter } from "node:path"
import { createInterface } from "node:readline"
import { submission } from "../../web/src/family/model.ts"
import { verifyReview } from "../../web/src/family/review.ts"

function check(ok) {
  if (!ok) throw new Error("Interview matrix mismatch")
}

// Enumerate independently of the editor options, including every permutation of the IDs.
const requests = []
function enumerate(personal, relatives = []) {
  if (relatives.length) {
    const sent = submission({ personal, relatives })
    check(sent && sent.personal === personal && JSON.stringify(sent.relatives) === JSON.stringify(relatives))
    requests.push(sent)
  }
  for (const id of ["a", "b", "c"]) {
    if (relatives.some(r => r.id === id)) continue
    check(!submission({ personal, relatives: [...relatives, { id }] }))
    for (const choice of ["yes", "no", "absent", "withheld"]) {
      enumerate(personal, [...relatives, { id, choice }])
    }
  }
}
for (const own of ["yes", "no"]) enumerate(own)
check(requests.length === 984)

const pins = JSON.parse(readFileSync(new URL("./interview-evidence.json", import.meta.url), "utf8"))
const pending = new Set(Object.values(pins.cases).map(v => v.reviewSha256))
check(pending.size === 7)
const hash = value => createHash("sha256").update(JSON.stringify(value)).digest("hex")
async function checkAttribution(raw, request) {
  for (const edit of [
    b => { b.response.subject = { reference: "Patient/synthetic-other" } },
    b => { b.response.source = { reference: "Patient/synthetic-other" } },
    b => { b.execution.composerName = b.composition.composer.name = "Other recorder" },
    b => { b.execution.startTime = b.composition.context.start_time.value = "2026-12-14T12:00:00Z" },
  ]) {
    const b = JSON.parse(raw)
    edit(b)
    // Recompute all transport digests to isolate the fixed headers from the checksums.
    b.sdcContext.nativeSha256 = hash(b.response)
    b.optContext.nativeSha256 = hash(b.composition)
    for (const key of ["execution", "response", "composition", "sdcContext", "optContext"]) {
      b.report[key + "Sha256"] = hash(b[key])
    }
    let refused = false
    try { await verifyReview(JSON.stringify(b), request) } catch { refused = true }
    check(refused)
  }
}
const jars = execFileSync("python3", ["-IB", "scripts/core.py", "classpath"], { encoding: "utf8", timeout: 45000 })
const child = spawn("java", ["-Xmx256m", "-cp", ".cache/core/classes" + delimiter + jars.trim(),
  "validation/authoring/InterviewMatrix.java"], { timeout: 420000, stdio: ["pipe", "pipe", "ignore"] })
const finished = new Promise(resolve => {
  child.once("error", () => resolve(false))
  child.once("close", code => resolve(code === 0))
})
child.stdin.on("error", () => child.kill())
child.stdin.end(requests.map(request => JSON.stringify(request) + "\n").join(""))
const samples = new Set()
let count = 0
try {
  for await (const raw of createInterface({ input: child.stdout })) {
    const request = requests[count++]
    check((await verifyReview(raw, request)).raw === raw)
    const sample = JSON.parse(raw).report.sampleSha256
    check(!samples.has(sample))
    samples.add(sample)
    if (pending.delete(createHash("sha256").update(raw).digest("hex"))) await checkAttribution(raw, request)
    const other = { ...request, personal: request.personal === "yes" ? "no" : "yes" }
    let refused = false
    try { await verifyReview(raw, other) } catch { refused = true }
    check(refused)
  }
  check(await finished && count === requests.length && pending.size === 0)
} finally {
  if (child.exitCode === null) child.kill()
}
console.log("984 ordered interviews matched the Java and TypeScript checks, including all seven offline validator inputs.")
