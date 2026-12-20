import type {
  MappingWorkspacePackage, MappingSetRevision, ModelRef, BindingUse, MappingRoute as Route, EndpointRef,
  MappingResult, MappingTargetPackage, MappingRequest, Direction, MappingPlan, MappingEvidence,
} from "../../../contracts/typescript/contracts.ts"
import { run, sha256 } from "../api.ts"
import type { Asset } from "../files.ts"
import { requireConversionWarning, same } from "../results.ts"
import type { Conversion, Document } from "../workspace.ts"

export type { Direction, Route, ModelRef, BindingUse, EndpointRef, MappingSetRevision }
export type ModelInfo = NonNullable<MappingResult["models"]>[number]
export type Field = ModelInfo["nodes"][number] & { modelAlias: string }
export type TrialInput = NonNullable<MappingRequest["inputs"]>[number]
export type Result = { raw: string; data: MappingResult }
export type Trial = Result & { assets: Asset[]; inputs: Asset[] }
export type MappingSet = {
  raw: string
  pkg: MappingWorkspacePackage
  revision: MappingSetRevision
  inspection: Result
  route?: Route
  form?: ModelRef
  template?: ModelRef
  generation?: Conversion
  trial?: Trial
}

export const directions = { forward: "TP → QR", reverse: "QR → TP" }
export const packageLimit = 6 * 1024 * 1024

function requireReply(valid: unknown): asserts valid {
  if (!valid) throw new Error("INVALID_REPLY")
}

export function content(pkg: MappingWorkspacePackage, id: string) {
  const doc = pkg.documents.find(d => d.id === id)
  if (!doc) throw new Error("MAPPING_PACKAGE_INVALID")
  return doc.content
}

export function selectRoute(set: MappingSet, route?: Route): MappingSet {
  const candidates = set.revision.models.filter(m => !route ||
    route.sourceAliases.includes(m.alias) || route.targetAliases.includes(m.alias))
  return { ...set, route, trial: undefined, form: candidates.find(m => m.kind === "questionnaire"),
    template: candidates.find(m => m.kind === "template") }
}

// Dual registration alone says nothing about the common executable scope.
export function capability(set: MappingSet) {
  const trial = set.trial?.data
  if (trial?.report.status === "blocked") {
    if (trial.comparison?.status === "failed") return "First leg completed · return failed"
    return "Trial blocked for this input"
  }
  const ready = set.revision.routes.filter(r => set.inspection.data.routes?.some(summary =>
    summary.routeId === r.id && summary.assessment.executionStatus === "ready"))
  if (!ready.length) return "Not executable"
  if (ready.length === set.revision.routes.length && ready.every(r =>
    ready.some(other => other.id === r.pairedRouteId && other.pairedRouteId === r.id && !partialScope(r, other))))
    return "Two-way within registered scope"
  if (new Set(ready.map(r => r.direction)).size === 2) return "Partially two-way"
  return ready[0].direction === "forward" ? "Forward only" : "Reverse only"
}

export function partialScope(first: Route, second: Route) {
  const fields = (r: Route) => r.bindings.filter(b => b.disposition !== "excluded").map(b => {
    const source = b.sourceEndpoints.map(key).sort(), target = b.targetEndpoints.map(key).sort()
    return JSON.stringify(r.direction === "forward" ? [source, target] : [target, source])
  }).sort()
  return !same(fields(first), fields(second))
}

export function activeFiles(set: MappingSet) {
  const { template, form, pkg } = set
  return {
    source: form && content(pkg, form.documentRef.id),
    release: form?.formatVersion,
    template: template?.format === "wt" ? content(pkg, template.documentRef.id) : undefined,
  }
}

export async function request(op: string, source: string): Promise<Result & { target: string }> {
  const command = { op, source }
  if (new TextEncoder().encode(JSON.stringify(command)).length > packageLimit) throw new Error("MAPPING_INPUT_LIMIT")
  const { result, target } = await run(command)
  const data: MappingResult = JSON.parse(result)
  requireReply(data?.schemaVersion === "1.0.0" && data.operation === op && data.report?.clinicalApproval === false)
  requireReply(data.report.status === "review" || (data.report.status === "blocked" && !target))
  requireConversionWarning(data.report.operationOutcome)
  if (op === "mapping-run" || op === "mapping-roundtrip") {
    for (const receipt of data.receipts ?? []) {
      if (receipt.report) requireConversionWarning(JSON.parse(receipt.report).report.operationOutcome)
    }
  } else requireReply(!target)
  return { raw: result, data, target }
}

// The worker checks the original package first (including duplicate keys). Never normalize
// an imported revision, its embedded document bytes or saved review evidence on open.
export async function inspect(raw: string, routeId?: string): Promise<MappingSet> {
  const inspection = await request("mapping-inspect", raw)
  const { data } = inspection
  if (data.report.status === "blocked" || !data.mappingRevisionLock)
    throw new Error(data.report.blockers[0] || "MAPPING_PACKAGE_INVALID")
  const pkg: MappingWorkspacePackage = JSON.parse(raw)
  requireReply(data.mappingRevisionLock.sha256 === pkg.revisionRef.sha256)
  await Promise.all(pkg.documents.map(async doc => requireReply(await sha256(doc.content) === doc.sha256)))
  const revision: MappingSetRevision = JSON.parse(content(pkg, pkg.revisionRef.id))
  const route = revision.routes.find(r => r.id === routeId) ?? revision.routes[0]
  return selectRoute({ raw, pkg, revision, inspection }, route)
}

async function doc(id: string, content: string) {
  return { id, content, mediaType: "application/json" as const, sha256: await sha256(content) }
}

export async function encode(revision: MappingSetRevision, documents: MappingWorkspacePackage["documents"],
  editingState: MappingWorkspacePackage["editingState"], previous?: MappingWorkspacePackage) {
  const id = previous?.revisionRef.id ?? "revision"
  const saved = await doc(id, JSON.stringify(revision))
  // Evidence remains attached to the original download, never a successor
  // with different bytes. Review-only decisions and receipts are separate docs.
  const stale = new Set<string>()
  if (previous && previous.revisionRef.sha256 !== saved.sha256) {
    for (const ref of previous.evidenceRefs) {
      const evidence: MappingEvidence = JSON.parse(content(previous, ref.id))
      stale.add(ref.id)
      if (evidence.decisionDocumentRef) stale.add(evidence.decisionDocumentRef.id)
      if (evidence.receiptRef) stale.add(evidence.receiptRef.id)
    }
  }
  const pkg: MappingWorkspacePackage = {
    schemaVersion: "1.0.0", kind: "workbench-mapping-package", editingState,
    revisionRef: { id, sha256: saved.sha256 },
    documents: [...documents.filter(d => d.id !== id && !stale.has(d.id)), saved],
    evidenceRefs: stale.size ? [] : previous?.evidenceRefs ?? [],
  }
  return JSON.stringify(pkg, null, 2) + "\n"
}

export async function empty(title: string) {
  const revision: MappingSetRevision = {
    id: "mapping-" + crypto.randomUUID(), title, usage: "synthetic-review", version: "1.0.0",
    requestedDirections: [], models: [], routes: [],
  }
  return inspect(await encode(revision, [], "draft"))
}

export function nextVersion(version: string) {
  const next = /^(?:[0-9]+\.[0-9]+\.|.+-revision-)[0-9]+$/.test(version)
    ? version.replace(/[0-9]+$/, n => String(BigInt(n) + 1n)) : version + "-revision-1"
  if (next.length > 128) throw new Error("MAPPING_VERSION_LIMIT")
  return next
}

export async function edit(set: MappingSet, update: Partial<MappingSetRevision>,
  documents = set.pkg.documents, routeId = set.route?.id, freeze = false) {
  const revision = { ...set.revision, ...update }
  if (set.pkg.editingState === "frozen") {
    revision.version = nextVersion(revision.version)
    revision.previousRevisionLock = { ...set.pkg.revisionRef, version: set.revision.version }
  }
  revision.requestedDirections = [...new Set(revision.routes.map(r => r.direction))]
  const raw = await encode(revision, documents, freeze ? "frozen" : "draft", set.pkg)
  const next = await inspect(raw, routeId)
  return { ...next, generation: update.models && update.models.length < set.revision.models.length ? undefined : set.generation }
}

function freeId(ids: string[], prefix: string) {
  let id = prefix
  for (let i = 2; ids.includes(id); i++) id = prefix + i
  return id
}

export async function addModel(set: MappingSet, input: Document, generated = false, companion?: string) {
  const form = input.format === "fhir"
  const opt = input.format === "opt14"
  if (!form && !opt && input.format !== "wt") throw new Error("MAPPING_FORMAT_UNSUPPORTED")
  const { models } = set.revision
  const alias = freeId([...models.map(m => m.alias), ...set.pkg.documents.map(d => d.id)], form ? "q" : "tp")
  const file = { ...await doc(alias, input.source), mediaType: opt ? "application/xml" as const : "application/json" as const }
  const neutral = opt && companion ? await doc(alias + "-companion", companion) : undefined
  if (models.some(m => m.documentRef.sha256 === file.sha256)) throw new Error("MODEL_ALREADY_REGISTERED")
  const source = opt ? {} : JSON.parse(input.source.replace(/^\uFEFF/, ""))
  const model: ModelRef = {
    alias, documentRef: { id: alias, sha256: file.sha256 }, dependencyRefs: [],
    neutralModelRef: neutral && { id: neutral.id, sha256: neutral.sha256 },
    derivation: generated ? "generated-definition" : "imported-definition",
    ...(form ? { kind: "questionnaire", format: "fhir", formatVersion: input.release,
      canonical: source.url, businessVersion: source.version }
      : opt ? { kind: "template", format: "opt", formatVersion: "XML-v1" }
      : { kind: "template", format: "wt", formatVersion: source.version, identity: source.templateId }),
  }
  if (models.some(m => m.kind === model.kind && (form
    ? model.canonical && model.canonical === m.canonical && model.businessVersion === m.businessVersion
    : model.identity && model.identity === m.identity))) throw new Error("MODEL_REVISION_MISMATCH")
  const next = await edit(set, { models: [...models, model] }, [...set.pkg.documents, file, ...neutral ? [neutral] : []])
  return next.route ? next : { ...next, [form ? "form" : "template"]: model }
}

export async function generatedPair(title: string, conversion: Conversion) {
  const { target, result, date, release, mode } = conversion
  if (!target || await sha256(target) !== conversion.targetHash) throw new Error("INVALID_REPLY")
  const first = await addModel(await empty(title), conversion)
  const reverse = conversion.format === "fhir"
  const next = await addModel(first, { date, release, mode, source: target, format: reverse ? "opt14" : "fhir" },
    true, reverse ? result : undefined)
  return { ...next, generation: conversion }
}

export function removeModel(set: MappingSet, model: ModelRef) {
  const models = set.revision.models.filter(m => m.alias !== model.alias)
  const documents = set.pkg.documents.filter(d => {
    if (d.id === model.documentRef.id) return models.some(m => m.documentRef.id === d.id)
    if (d.id === model.neutralModelRef?.id) return models.some(m => m.neutralModelRef?.id === d.id)
    return true
  })
  return edit(set, { models }, documents)
}

export function register(revision: MappingSetRevision, templates: string[], forms: string[], choice: Direction | "both") {
  const routes = [...revision.routes]
  const selected: Direction[] = choice === "both" ? ["forward", "reverse"] : [choice]
  const ordered = (r: Route) => r.direction === "forward" ? [r.sourceAliases, r.targetAliases] : [r.targetAliases, r.sourceAliases]
  const match = (r: Route) => JSON.stringify(ordered(r)) === JSON.stringify([templates, forms])
  for (const direction of selected) {
    if (routes.some(r => r.direction === direction && match(r))) throw new Error("ROUTE_ALREADY_REGISTERED")
    const id = freeId(routes.map(r => r.id), direction)
    const [sourceAliases, targetAliases] = direction === "forward" ? [templates, forms] : [forms, templates]
    const paired = routes.findIndex(r => r.direction !== direction && !r.pairedRouteId && match(r))
    const mode = sourceAliases.length === 1 ? targetAliases.length === 1 ? "one-to-one" : "split"
      : targetAliases.length === 1 ? "merge" : "many-to-many"
    const route: Route = {
      id, direction, sourceAliases, targetAliases, bindings: [], contextRequirements: [],
      scope: { sourceEndpointRefs: [], targetEndpointRefs: [], excludedEndpointRefs: [] },
      assembly: { mode, groupKeys: ["subject", "eventId", "startTime"], orderPolicy: "input-order",
        missingPolicy: "reject", conflictPolicy: "reject", outputCardinality: "one-per-input" },
    }
    if (paired >= 0) {
      route.pairedRouteId = routes[paired].id
      routes[paired] = { ...routes[paired], pairedRouteId: id }
    }
    routes.push(route)
  }
  return routes
}

export function removeRoute(revision: MappingSetRevision, id: string) {
  return revision.routes.filter(r => r.id !== id)
    .map(r => r.pairedRouteId === id ? { ...r, pairedRouteId: undefined } : r)
}

export function endpoint({ modelAlias, graphKind, nodeId, sourceLocator, linkId }: Field): EndpointRef {
  return { modelAlias, graphKind, nodeId, sourceLocator, linkId }
}

export function key(e: { modelAlias: string; nodeId: string }) {
  return JSON.stringify([e.modelAlias, e.nodeId])
}

// A batch association is a declared binding, never an index shared by two lists.
export function targetFor(route: Route, alias: string) {
  const targets = new Set(route.bindings.filter(b => b.disposition === "selected" &&
    b.sourceEndpoints.some(e => e.modelAlias === alias)).flatMap(b => b.targetEndpoints.map(e => e.modelAlias)))
  return targets.size === 1 ? [...targets][0] : undefined
}

export function changeBinding(revision: MappingSetRevision, route: Route, id: string | undefined,
  value?: Pick<BindingUse, "sourceEndpoints" | "targetEndpoints" | "disposition" | "rationale">) {
  const bindings = route.bindings.filter(b => b.id !== id)
  if (value) {
    const all = revision.routes.flatMap(r => r.bindings.map(b => b.id))
    bindings.push({ ...value, id: id || freeId(all, "binding"), property: "value" })
  }
  const unique = (refs: EndpointRef[]) => [...new Map(refs.map(e => [key(e), e])).values()]
  const scope = {
    sourceEndpointRefs: unique(bindings.filter(b => b.disposition !== "excluded").flatMap(b => b.sourceEndpoints)),
    targetEndpointRefs: unique(bindings.flatMap(b => b.targetEndpoints)),
    excludedEndpointRefs: unique(bindings.filter(b => b.disposition === "excluded").flatMap(b => b.sourceEndpoints)),
  }
  return revision.routes.map(r => r.id === route.id ? { ...r, bindings, scope, implementationRef: undefined } : r)
}

function base(set: MappingSet, route: Route, date: string): MappingRequest {
  return { schemaVersion: "1.0.0", workspace: set.raw, routeId: route.id,
    direction: route.direction, date, mode: "synthetic-only" }
}

export async function checkPlan(set: MappingSet, route: Route, date: string): Promise<Result> {
  const result = await request("mapping-plan", JSON.stringify(base(set, route, date)))
  const { plan, planLock, report } = result.data
  if (report.status === "blocked") return result
  requireReply(plan && planLock && await sha256(plan) === planLock.sha256)
  const parsed: MappingPlan = JSON.parse(plan)
  requireReply(parsed.routeId === route.id && parsed.direction === route.direction && parsed.date === date &&
    parsed.mappingRevisionLock.sha256 === set.pkg.revisionRef.sha256 && parsed.mode === "synthetic-only")
  return result
}

// Validate every occurrence against its ordered output lock before exposing *any*
// download. Repeated bytes and model aliases need not denote the same event.
export async function verifiedTargets(data: MappingResult, target: string): Promise<Asset[]> {
  const outputs = data.outputs ?? []
  if (!target) {
    requireReply(!outputs.length && !data.targetKind && !data.targetSha256)
    return []
  }
  requireReply(data.report.status === "review" && !data.report.blockers.length &&
    await sha256(target) === data.targetSha256 && outputs.length &&
    new Set(outputs.map(o => o.outputId)).size === outputs.length)
  if (data.targetKind === "native") {
    requireReply(outputs.length === 1 && outputs[0].sha256 === data.targetSha256)
    return [{ title: "Trial output · " + outputs[0].format, filename: "trial-output.json", raw: target }]
  }
  const pkg: MappingTargetPackage = JSON.parse(target)
  requireReply(data.targetKind === "mapping-package" && pkg.kind === "workbench-mapping-target" &&
    pkg.schemaVersion === "1.0.0" && pkg.outputs?.length === outputs.length && outputs.length > 1)
  const files = await Promise.all(pkg.outputs.map(async (output, index) => {
    const lock = outputs[index]
    requireReply(lock.outputId === output.outputId && lock.alias === output.alias && lock.format === output.format &&
      lock.sha256 === output.sha256 && typeof output.content === "string" && lock.sha256 === await sha256(output.content))
    return { title: "Output " + lock.outputId + " · " + lock.alias + " · " + lock.eventId,
      filename: "output-" + (index + 1) + ".json", raw: output.content }
  }))
  return [{ title: "Trial output package", filename: "mapping-targets.json", raw: target }, ...files]
}

export async function verifyReceipts(data: MappingResult, route: Route, inputs: TrialInput[],
  plan: Result, returning?: Result) {
  const { receipts = [], outputs = [] } = data
  requireReply(receipts.length === inputs.length * (returning ? 2 : 1) && outputs.length === inputs.length)
  requireReply(same(data.planLock, plan.data.planLock) && (!returning || data.comparison?.status === "passed"))
  await Promise.all(receipts.map(async (receipt, index) => {
    const i = index % inputs.length
    const input = inputs[i]
    const previous = index >= inputs.length ? receipts[i].outputs[0] : undefined
    const inputId = previous ? previous.outputId : inputs.length === 1 ? "input" : input.inputId
    const eventId = inputs.length === 1 ? "single" : input.eventId
    const inputHash = previous ? previous.sha256 : await sha256(input.input)
    const contextHash = await sha256(previous ? input.returnContext! : input.context)
    const alias = previous ? previous.alias : input.alias
    const target = previous ? input.alias : targetFor(route, input.alias)
    const direction = previous ? route.direction === "forward" ? "reverse" : "forward" : route.direction
    requireReply(receipt.status === "review" && receipt.direction === direction &&
      same(receipt.planLock, (previous ? returning : plan)?.data.planLock) &&
      same(receipt.inputLocks, [{ id: inputId, sha256: inputHash }]) && receipt.contextLock.sha256 === contextHash &&
      same(receipt.trace, [eventId, alias, inputId]) && receipt.outputs.length === 1)
    const output = receipt.outputs[0]
    const { report } = JSON.parse(receipt.report)
    requireReply(output.alias === target && output.inputId === inputId && output.eventId === eventId &&
      report.status === "review" && report.clinicalApproval === false &&
      report.source.sha256 === inputHash && report.contextSha256 === contextHash &&
      report.target.sha256 === output.sha256 && report.target.format === output.format)
    if (!returning || previous) requireReply(same(output, outputs[i]))
  }))
}

export async function execute(set: MappingSet, route: Route, date: string, inputs: TrialInput[],
  plan: Result, returning?: Result): Promise<Trial> {
  const requestBody: MappingRequest = { ...base(set, route, date), plan: plan.data.plan, returnPlan: returning?.data.plan }
  if (!requestBody.plan || (returning && !requestBody.returnPlan)) throw new Error("STALE_MAPPING_PLAN")
  if (!inputs.length || inputs.some(i => !i.input || !i.context || returning && !i.returnContext))
    throw new Error("CONTEXT_REQUIRED")
  if (inputs.length === 1) {
    requestBody.input = inputs[0].input
    requestBody.context = inputs[0].context
    if (returning) requestBody.returnContext = inputs[0].returnContext
  } else requestBody.inputs = inputs.map(i => ({ ...i, returnContext: returning ? i.returnContext : undefined }))
  const { data, raw, target } = await request(returning ? "mapping-roundtrip" : "mapping-run", JSON.stringify(requestBody))
  if (data.report.status === "review") {
    requireReply(data.mappingRevisionLock?.sha256 === set.pkg.revisionRef.sha256)
    await verifyReceipts(data, route, inputs, plan, returning)
  }
  const assets = await verifiedTargets(data, target)
  return { data, raw, assets, inputs: inputs.map((input, i) => ({
    title: "Trial input · " + input.alias + " · " + input.eventId, filename: "trial-input-" + (i + 1) + ".json", raw: input.input,
  })) }
}

export function files(set: MappingSet): Asset[] {
  const result: Asset[] = [
    { title: "Mapping package", filename: "mapping-package.json", raw: set.raw },
    { title: "Inspection report", filename: "mapping-inspection.json", raw: set.inspection.raw },
  ]
  if (set.trial) result.push({ title: "Trial receipt", filename: "mapping-receipt.json", raw: set.trial.raw },
    ...set.trial.assets)
  if (set.generation) result.push({ title: "Generation report", filename: "mapping-generation.json", raw: set.generation.result })
  const { route } = set
  const order = [...route?.sourceAliases ?? [], ...route?.targetAliases ?? [], ...set.revision.models.map(m => m.alias)]
  for (const alias of new Set(order)) {
    const model = set.revision.models.find(m => m.alias === alias)!
    result.push({ title: alias + " · " + model.kind, filename: alias + (model.format === "opt" ? ".xml" : ".json"),
      raw: content(set.pkg, model.documentRef.id) })
  }
  return result
}
