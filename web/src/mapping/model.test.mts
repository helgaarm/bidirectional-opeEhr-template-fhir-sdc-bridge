import { strict as assert } from "node:assert"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import type {
  MappingOutputLock, MappingResult, MappingSetRevision, MappingWorkspacePackage, RunReceipt,
} from "../../../contracts/typescript/contracts.ts"
import { sha256 } from "../api.ts"
import {
  capability, changeBinding, content, encode, nextVersion, partialScope, register, removeRoute, targetFor,
  verifiedTargets, verifyReceipts, type Result, type TrialInput,
} from "./model.ts"

const fixture = (name: string) => readFileSync(new URL("../../../examples/" + name, import.meta.url), "utf8")
const batch: MappingWorkspacePackage = JSON.parse(fixture("workbench-mapping/batch-package.json"))
const revision: MappingSetRevision = JSON.parse(content(batch, batch.revisionRef.id))
const [forward, reverse] = revision.routes

test("one-way registrations are independent, including cross-package references and exclusions", () => {
  const bare = { ...revision, routes: [] }
  const routes = register(bare, ["tp", "tp2"], ["q"], "both")
  assert.deepEqual(routes.map(r => r.assembly.mode), ["merge", "split"])
  assert.equal(routes[0].pairedRouteId, routes[1].id)
  assert.equal(routes[1].pairedRouteId, routes[0].id)
  const sourceEndpoints = [{ modelAlias: "tp", graphKind: "clinical" as const, nodeId: "at0002" }]
  const targetEndpoints = ["q", "q2"].map(modelAlias => ({ modelAlias, graphKind: "form" as const, nodeId: "count" }))
  const proposed = changeBinding(revision, forward, undefined, {
    sourceEndpoints, targetEndpoints, disposition: "proposed", rationale: "Review repeated values",
  })
  assert.equal(proposed[0].implementationRef, undefined)
  assert.deepEqual(proposed[1], reverse)
  assert.equal(partialScope(forward, reverse), false)
  assert.equal(partialScope(proposed[0], reverse), true)
  assert.equal(proposed[0].scope.targetEndpointRefs.filter(e => e.nodeId === "count").length, 2)
  const excluded = changeBinding({ ...revision, routes: proposed }, proposed[0], proposed[0].bindings.at(-1)!.id, {
    sourceEndpoints, targetEndpoints: [], disposition: "excluded", rationale: "No corresponding value",
  })
  assert.deepEqual(excluded[0].scope.excludedEndpointRefs, sourceEndpoints)
  assert.equal(removeRoute(revision, reverse.id)[0].pairedRouteId, undefined)
  assert.equal(revision.routes.length, 2)
  assert.throws(() => register(revision, ["tp", "tp2"], ["q", "q2"], "both"), /ROUTE_ALREADY_REGISTERED/)
})

test("batch correspondence uses declared endpoint aliases even if target order differs", () => {
  const reversed = { ...forward, targetAliases: [...forward.targetAliases].reverse() }
  assert.equal(targetFor(reversed, "tp"), "q")
  assert.equal(targetFor(reversed, "tp2"), "q2")
  assert.equal(targetFor(reverse, "q2"), "tp2")
  assert.equal(targetFor({ ...forward, bindings: [] }, "tp"), undefined)
})

test("non-numeric revisions are preserved as opaque prefixes and evidence stays with its subject", async () => {
  assert.equal(nextVersion("1.0.4"), "1.0.5")
  assert.equal(nextVersion("pilot-2026"), "pilot-2026-revision-1")
  assert.equal(nextVersion("pilot-2026-revision-1"), "pilot-2026-revision-2")
  const previous = structuredClone(batch)
  for (const id of ["receipt", "decision", "review"]) {
    const content = id === "review"
      ? JSON.stringify({ decisionDocumentRef: { id: "decision" }, receiptRef: { id: "receipt" } }) : "{}"
    const sha = await sha256(content)
    previous.documents.push({ id, sha256: sha, content, mediaType: "application/json" })
    if (id === "review") previous.evidenceRefs.push({ id, sha256: sha })
  }
  const modified = { ...revision, version: nextVersion(revision.version), previousRevisionLock: batch.revisionRef }
  const raw = await encode(modified, previous.documents, "draft", previous)
  const next: MappingWorkspacePackage = JSON.parse(raw)
  assert.deepEqual(next.evidenceRefs, [])
  assert.equal(previous.evidenceRefs.length, 1)
  assert.equal(next.documents.length, batch.documents.length)
  assert.equal(next.revisionRef.sha256, await sha256(JSON.stringify(modified)))
  for (const doc of batch.documents.filter(d => d.id !== batch.revisionRef.id))
    assert.equal(content(next, doc.id), doc.content)
  assert.doesNotMatch(raw, /Patient\/synthetic-1|Indoor measurement/)
})

const report = { status: "review" as const, blockers: [], clinicalApproval: false as const,
  operationOutcome: JSON.parse(fixture("../contracts/conversion-warning.json")) }

test("a failed return can never claim successful two-way coverage", () => {
  const inspection: Result = { raw: "", data: { schemaVersion: "1.0.0", report, operation: "mapping-inspect",
    routes: revision.routes.map(r => ({ routeId: r.id, direction: r.direction, assessment: {
      executionStatus: "ready", blockers: [], requiredContextKeys: [],
      coverage: { selected: r.bindings.length, excluded: 0, uncovered: 0, proposed: 0 },
    } })) } }
  const set = { raw: "", pkg: batch, revision, inspection }
  assert.equal(capability(set), "Two-way within registered scope")
  assert.equal(capability({ ...set, trial: { raw: "", inputs: [], assets: [], data: {
    schemaVersion: "1.0.0", operation: "mapping-roundtrip", report: { ...report, status: "blocked" },
    comparison: { status: "failed", scope: "test", checks: [] },
  } } }), "First leg completed · return failed")
})

test("only a fully verified multi-output package can release individual exact targets", async () => {
  const value = '{"answer":171.20}\r\n'
  const hash = await sha256(value)
  const outputs = [1, 2].map(i => ({ alias: "q", outputId: "out-" + i, eventId: "e-" + i, inputId: "in-" + i,
    format: "response", sha256: hash }))
  const entries = outputs.map(({ outputId, alias, format, sha256 }) => ({ outputId, alias, format, sha256, content: value }))
  const wrap = (outputs: typeof entries) => JSON.stringify({ schemaVersion: "1.0.0", kind: "workbench-mapping-target", outputs })
  const target = wrap(entries)
  const result: MappingResult = { schemaVersion: "1.0.0", operation: "mapping-run", report,
    targetKind: "mapping-package", outputs, targetSha256: await sha256(target) }
  const files = await verifiedTargets(result, target)
  assert.deepEqual(files.map(f => f.raw), [target, value, value])
  for (const bad of [[entries[0]], entries.toReversed(), [entries[0], entries[0]],
    [entries[0], { ...entries[1], content: value.trimEnd() }]]) {
    const text = wrap(bad)
    await assert.rejects(verifiedTargets({ ...result, targetSha256: await sha256(text) }, text), /INVALID_REPLY/)
  }
  await assert.rejects(verifiedTargets(result, ""), /INVALID_REPLY/)
  await assert.rejects(verifiedTargets({ ...result, report: { ...report, status: "blocked" } }, target), /INVALID_REPLY/)
})

test("receipt locks bind source, context and both legs to their exact occurrences", async () => {
  const inputs: TrialInput[] = [{ alias: "tp", inputId: "input", eventId: "single", input: "input bytes",
    context: "first context", returnContext: "return context" }]
  const lock = async (id: string, bytes: string) => ({ id, sha256: await sha256(bytes) })
  const planLock = await lock("first", "first plan")
  const backLock = await lock("back", "return plan")
  const first: MappingOutputLock = { outputId: "o1", inputId: "input", eventId: "single", alias: "q",
    format: "response", sha256: await sha256("native response") }
  const last = { ...first, inputId: first.outputId, outputId: "o2", alias: "tp", format: "composition",
    sha256: await sha256(inputs[0].input) }
  async function receipt(output: MappingOutputLock, returning = false): Promise<RunReceipt> {
    const inputLock = { id: output.inputId, sha256: returning ? first.sha256 : last.sha256 }
    const contextLock = await lock("context", returning ? inputs[0].returnContext! : inputs[0].context)
    return { id: output.outputId, planLock: returning ? backLock : planLock, direction: returning ? "reverse" : "forward",
      status: "review", contextLock, inputLocks: [inputLock], outputs: [output],
      trace: ["single", returning ? "q" : "tp", output.inputId],
      report: JSON.stringify({ report: { ...report, source: inputLock,
        contextSha256: contextLock.sha256, target: output } }) }
  }
  const data: MappingResult = { schemaVersion: "1.0.0", operation: "mapping-roundtrip", report, planLock,
    comparison: { status: "passed", scope: "pair", checks: [] }, outputs: [last],
    receipts: [await receipt(first), await receipt(last, true)] }
  const plan: Result = { raw: "", data: { ...data, operation: "mapping-plan" } }
  const back: Result = { raw: "", data: { ...plan.data, planLock: backLock } }
  await verifyReceipts(data, forward, inputs, plan, back)
  for (const input of [{ input: "different input" }, { context: "changed" }, { returnContext: "changed" }])
    await assert.rejects(verifyReceipts(data, forward, [{ ...inputs[0], ...input }], plan, back), /INVALID_REPLY/)
  await assert.rejects(verifyReceipts({ ...data, outputs: [{ ...last, eventId: "swapped" }] },
    forward, inputs, plan, back), /INVALID_REPLY/)
})
