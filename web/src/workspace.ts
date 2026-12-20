import { example, run, type Reply } from "./api.ts"
import { requireConversionWarning } from "./results.ts"
import type { MappingSet } from "./mapping/model.ts"

export const formats = {
  wt: "Web Template", fhir: "Questionnaire", opt14: "OPT 1.4 XML", adl14: "ADL 1.4",
  adl2: "ADL 2", opt2: "OPT 2", oet: "OET",
}
export type Format = keyof typeof formats
export const releases = { "4.0.1": "R4", "4.3.0": "R4B", "5.0.0": "R5" }
export type Release = keyof typeof releases
export const advanced = (format: Format) => format !== "wt" && format !== "fhir"
export const today = () => new Date().toISOString().slice(0, 10)

export type Settings = {
  format: Format; release: Release; mode: "strict" | "extended"; date: string; language?: string
}
export type Document = Settings & {
  source: string; dependency?: string; key?: string; expressionSource?: string
}
type Label = { text: string; language: string }
type Bounds = { min?: number; max?: number | null }
type Endpoint = { value: string; inclusive: boolean }
type Clinical = {
  id: string; parentId?: string; rmClass: string; nodeId?: string; archetypeId?: string; path?: string
  labels?: Label[]; occurrences?: Bounds; existence?: Bounds; semantics?: { status: string }
  quantity?: { units: Array<{ symbol: string; precision?: Bounds; range?: { min?: Endpoint; max?: Endpoint } }> }
}
type Item = {
  linkId: string; text?: string; type: string; required?: boolean; repeats?: boolean; item?: Item[]
  code?: Array<{ code?: string; system?: string; version?: string; display?: string }>
  readOnly?: boolean; maxLength?: number; answerValueSet?: string; answerOption?: unknown[]; enableWhen?: unknown[]
}
type Resource = Record<string, unknown> & { title?: string; item?: Item[] }
type Binding = {
  sourceId?: string; targetId?: string; formId?: string; path?: string; disposition: string; pointer: string
  nodeId?: string; linkId?: string; classification?: string
}
export type Loss = { code: string; sourceId: string; pointer: string; document: string; required: boolean; property: string }
type Identity = { format: string; version: string; sha256?: string; templateId?: string }
type Envelope = {
  report: {
    operationOutcome: unknown
    id: string; date: string; mode: string; status: string; source: Identity; target: Identity
    engineVersion: string; losses: Loss[]; reviewRequired?: string[]
    coverage: { structural: { total: number; projected: number; metadataOnly: number }; semantic: { status: string } }
    mappingPolicy: { id: string; version: string; sha256: string }
  }
  canonical: {
    metadata: { title?: Label[]; language?: string }
    clinical: { nodes: Clinical[] }
    form: { items: { id: string; linkId: string; parentId?: string; labels?: Label[] }[] }
  }
  manifest: { nodes?: Binding[]; items?: Binding[] }
  opt?: { sha256?: string }
}
export type Row = {
  id: string; label: string; parent?: string; depth: number; clinical?: Clinical; form?: Item
  binding: Binding; losses: Loss[]; projected: boolean; archetype?: string
  owner?: Clinical; clinicalLabel?: string
}
// A conversion and a registered model set share one application workspace.
// Two independent definitions can be inspected without first creating a draft.
export type Workspace = Conversion | MappingSet
export type Conversion = Document & Reply & {
  title: string; rows: Row[]; report: Envelope["report"]; questionnaire?: Resource
  targetHash?: string; lang?: string
}

export const samples: Array<{ key: string; title: string; format: Format; release?: Release; note: string }> = [
  { key: "vitals", title: "Vital signs", format: "wt", note: "Blood pressure, pulse, temperature and oxygen saturation" },
  { key: "medicines", title: "Medicines you take", format: "fhir", note: "Independent intake form with nested and repeated answers" },
  { key: "measures", title: "Measurement notes", format: "fhir", note: "Repeating groups, height, step counts and remarks" },
  { key: "expressions", title: "Packet request", format: "fhir", note: "SDC launch context, initialization and calculation" },
  { key: "equipment", title: "Equipment check", format: "wt", note: "Synthetic openEHR example for structural comparison" },
  { key: "bench", title: "Synthetic equipment checks", format: "wt", note: "Finite repeats, unit precision and metadata-only fields" },
  { key: "constrained", title: "Intake constraints", format: "fhir", note: "Limits on draft storage conversion" },
  { key: "intake5", title: "Intake · R5", format: "fhir", release: "5.0.0", note: "Version-specific answer options and constraints" },
  { key: "translated", title: "Bench check", format: "adl2", note: "English, Norwegian Bokmål and Nynorsk labels" },
  { key: "oet", title: "Bench inspection", format: "oet", release: "4.3.0", note: "An OET with its local ADL 1.4 dependency" },
]
export async function sample(key: string): Promise<Document> {
  const data = samples.find(s => s.key === key)
  if (!data) throw new Error("INVALID_KEY")
  const raw = await example(key)
  const expressions = key === "expressions"
  return {
    source: expressions ? JSON.stringify(JSON.parse(raw).questionnaire) : raw,
    expressionSource: expressions ? raw : undefined,
    dependency: data.format === "oet" ? await example("dependency") : undefined,
    key, mode: "extended", date: today(), format: data.format, release: data.release || "4.0.1",
  }
}

// Suggestions only. The chosen version is explicit and the local reader validates the original bytes.
export function detect(source: string): Format | undefined {
  if (/^\s*\{/.test(source)) {
    try {
      const value = JSON.parse(source)
      if (value.resourceType === "Questionnaire") return "fhir"
      if (value.tree && value.templateId) return "wt"
    } catch { /* let the reader report invalid JSON */ }
  }
  const header = source.slice(0, 2048)
  if (/operational_template\s*\(\s*adl_version=2/.test(header)) return "opt2"
  if (/archetype\s*\(\s*adl_version=2/.test(header)) return "adl2"
  if (/archetype\s*\(\s*adl_version=1/.test(header)) return "adl14"
  if (/<(?:\w+:)?template\b/.test(header) && header.includes("openEHR/v1/Template")) return "oet"
  if (/<(?:\w+:)?template\b/.test(header) && header.includes("schemas.openehr.org/v1")) return "opt14"
}

export async function convert(doc: Document): Promise<Conversion> {
  const { format, release, source, mode, date, language, dependency } = doc
  const reply = await run({
    op: "convert", format, release, source, mode, date,
    language: advanced(format) && language ? language : undefined,
    dependency: format === "oet" ? dependency : undefined,
  })
  return workspace(doc, reply)
}

export function workspace(doc: Document, reply: Reply): Conversion {
  const { canonical, manifest, report, opt }: Envelope = JSON.parse(reply.result)
  requireConversionWarning(report.operationOutcome)
  const reverse = doc.format === "fhir"
  const q = reverse ? doc.source : reply.target
  const questionnaire: Resource | undefined = q ? JSON.parse(q.replace(/^\uFEFF/, "")) : undefined
  const lang = doc.language || canonical.metadata.language
  const local = (labels?: Label[]) => labels?.find(v => v.language === lang)?.text || labels?.[0]?.text
  const title = doc.key === "expressions" ? "Packet request" :
    local(canonical.metadata.title) || questionnaire?.title || report.source.templateId || "Untitled model"
  const items = new Map<string, Item>()
  function visit(item: Item) {
    items.set(item.linkId, item)
    item.item?.forEach(visit)
  }
  questionnaire?.item?.forEach(visit)
  const clinical = new Map(canonical.clinical.nodes.map(n => [n.id, n]))
  const forms = new Map(canonical.form.items.map(n => [n.id, n]))
  const issues = new Map<string, Loss[]>()
  for (const loss of report.losses) {
    if (!issues.has(loss.sourceId)) issues.set(loss.sourceId, [])
    issues.get(loss.sourceId)!.push(loss)
  }
  const rows = (manifest.nodes || manifest.items || []).map((binding): Row => {
    const node = clinical.get((reverse ? binding.targetId : binding.sourceId) || "")
    const spec = forms.get(binding.formId || "")
    const form = items.get(binding.linkId || "")
    const id = (reverse ? binding.formId : binding.sourceId)!
    const origin = reverse ? spec : node
    const label = (reverse ? form?.text : local(node?.labels)) || form?.text ||
      local(spec?.labels) || node?.nodeId || form?.linkId || node?.rmClass || id
    let depth = 0
    let parent = origin?.parentId
    while (parent && depth < 100) {
      depth++
      parent = (reverse ? forms : clinical).get(parent)?.parentId
    }
    const owner = node?.parentId ? clinical.get(node.parentId) : undefined
    let ancestor = node
    while (ancestor?.parentId && !ancestor.archetypeId) ancestor = clinical.get(ancestor.parentId)
    return {
      id, label, parent: origin?.parentId, depth, binding, form, clinical: node,
      losses: issues.get(id) || [], projected: binding.disposition === "projected",
      owner: reverse && owner?.rmClass === "ELEMENT" ? owner : undefined,
      clinicalLabel: local(node?.labels),
      archetype: ancestor?.archetypeId,
    }
  })
  return { ...doc, ...reply, questionnaire, rows, report, title, lang, targetHash: opt?.sha256 || report.target.sha256 }
}

export function cardinality(value?: Bounds) {
  if (!value) return "—"
  return String(value.min ?? 0) + ".." + (value.max == null ? "*" : value.max)
}

export function diagnostic(error: unknown) {
  const code = error instanceof Error && /^[A-Z0-9_]{3,70}$/.test(error.message) ? error.message : "LOCAL_ERROR"
  const hints: Record<string, string> = {
    INVALID_REPLY: "The local conversion report could not be verified.",
    MODEL_REVISION_MISMATCH: "The model bytes differ from the registered revision. Check its version before replacing it.",
    MODEL_ALREADY_REGISTERED: "This definition is already in the set. Select it below to register another route.",
    DIRECTION_NOT_REGISTERED: "Register this direction before running the route.",
    MAPPING_IMPLEMENTATION_UNAVAILABLE: "No admitted implementation matches this route.",
    MAPPING_FORMAT_UNSUPPORTED: "Choose a Web Template 2.3, supported OPT XML or Questionnaire.",
    MODEL_READER_UNAVAILABLE: "This model does not match a supported reader. Check the scoped OPT XML subset, Web Template or Questionnaire release.",
    ROUTE_ALREADY_REGISTERED: "This direction is already registered for the selected models.",
    MAPPING_VERSION_LIMIT: "The next revision would exceed the version length limit.",
    INSTANCE_READER_UNAVAILABLE: "Use a supported synthetic COMPOSITION with EVALUATION content.",
    INVALID_MAPPING_PACKAGE: "Check the package format and schema version.",
    CONTEXT_REQUIRED: "Supply the synthetic input and its explicit execution context.",
    STALE_MAPPING_PLAN: "The workspace has changed. Check the plan again.",
    MAPPING_PACKAGE_INVALID: "Check the package version, references and exact document bytes.",
    MAPPING_INPUT_LIMIT: "The mapping file or its encoded request exceeds the local size limit.",
    LOCAL_CONNECTION_FAILED: "Check that the loopback server is running.",
    INPUT_LIMIT: "Choose a non-empty file up to 256 KiB for JSON or 1 MiB for native formats.",
    BUSY: "The local worker is occupied. Wait for the other operation to finish and try again.",
    FORMAT_REFUSED: "Check the native format, language, constraints and any required dependency.",
    INVALID_QUESTIONNAIRE: "Check the Questionnaire structure, release and unique linkIds.",
    INVALID_WEB_TEMPLATE: "Check the Web Template structure, types and version.",
    INVALID_JSON: "Check the JSON syntax and duplicate properties.",
    ARCHETYPE_REFUSED: "The R4 result failed replay or draft validation. Check reader dependencies and the report.",
    INVALID_UTF8: "Save the file as UTF-8.",
    INVALID_DATE: "Choose a valid report date.",
  }
  return (hints[code] || "The local reader could not process this input. Check format, version and size.") + " (" + code + ")"
}
