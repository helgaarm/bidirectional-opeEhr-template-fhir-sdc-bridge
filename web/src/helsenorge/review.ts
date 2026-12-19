import { example, readFile, run, sha256, type Reply } from "../api.ts"
import { section } from "../files.ts"
import { requireConversionWarning } from "../results.ts"

export const release = "4.0.1"
export const languages = { nb: "Bokmål", nn: "Nynorsk", en: "English" }
export type Language = keyof typeof languages
export type Mode = "strict" | "extended"
export type Settings = { date: string; mode: Mode }
type Input = File | string | { sample: string }
export type Request = Settings & (
  | { action: "project" | "localize"; source: Input; mapping: Input; language: string }
  | { action: "inspect" | "task"; source: Input }
  | { action: "authoring"; source: Input; reExport: Input }
  | { action: "response"; source: string; response: Input }
)
export type Finding = { code: string; document: string; pointer: string; severity: "warning" | "error" }
export type Variant = { language?: string; pointer: string }
type Result = Settings & {
  operationOutcome?: unknown
  projection?: { operationOutcome?: unknown }
  status: "review" | "blocked"
  action: Request["action"]
  release: string
  sourceSha256: string
  mappingSha256?: string
  requestedLanguage?: string
  responseSha256?: string
  reExportSha256?: string
  targetSha256?: string
  productionReady: boolean
  profileAsserted: boolean
  clinicalEquivalence: string
  independentValidation: string
  manifest?: { approval: string; language: string }
  issues: Finding[]
  policy: { id: string; version: string; scope: string }
  authoring?: { sourceVariants?: Variant[]; reExportVariants?: Variant[] }
  task?: {
    route: string
    taskPointer?: string
    focusPointer?: string
    variants?: { pointer: string; language?: string; focusMatch: boolean }[]
  }
}
export type Review = Reply & Settings & {
  action: Request["action"]; source: string; mapping?: string; reExport?: string; response?: string
  data: Result; form?: Record<string, unknown>
}

function load(input: Input, limit?: number) {
  if (typeof input === "string") return input
  return "sample" in input ? example(input.sample) : readFile(input, limit)
}

// Keep documents as text throughout. Only the local reader interprets imported
// definitions. A parsed copy of a reviewed form feeds the bounded preview.
export async function review(request: Request, current: () => boolean): Promise<Review | undefined> {
  const { action, date, mode } = request
  const source = await load(request.source, action === "task" ? 1024 * 1024 : undefined)
  const extras = "mapping" in request ? { mapping: await load(request.mapping), language: request.language }
    : "reExport" in request ? { reExport: await load(request.reExport) }
    : "response" in request ? { response: await load(request.response) } : {}
  if (!current()) return
  const input = { action, source, date, mode, ...extras }
  const reply = await run({ op: "helsenorge", release, ...input })
  const data: Result = JSON.parse(reply.result)
  if (action === "project") {
    requireConversionWarning(data.operationOutcome)
    // An early source refusal can precede projection. Verify both reports
    // whenever the projection ran, then display only the outer notice.
    if (data.status === "review" || "projection" in data || "openEhrManifest" in data)
      requireConversionWarning(data.projection?.operationOutcome)
  } else if ("operationOutcome" in data || "projection" in data) throw new Error("INVALID_REPLY")
  const draft = data.status === "review" && (action === "project" || action === "localize")
  if (data.action !== action || data.release !== release || data.date !== date || data.mode !== mode
      || !["review", "blocked"].includes(data.status) || !Array.isArray(data.issues)
      || data.productionReady !== false || data.profileAsserted !== false || data.clinicalEquivalence !== "not-assessed"
      || data.independentValidation !== "not-run" || data.policy?.scope !== "helsenorge-synthetic-review-only"
      || data.status === "review" && data.issues.some(issue => issue.severity === "error")
      || draft !== !!reply.target || draft !== ("questionnaire" in data) || draft !== ("targetSha256" in data))
    throw new Error("INVALID_REPLY")
  // Even a blocked report must describe these exact input files.
  if (data.sourceSha256 !== await sha256(source) || data.requestedLanguage !== extras.language
      || data.mappingSha256 !== (extras.mapping && await sha256(extras.mapping))
      || data.responseSha256 !== (extras.response && await sha256(extras.response))
      || data.reExportSha256 !== (extras.reExport && await sha256(extras.reExport))) throw new Error("INVALID_REPLY")
  const raw = data.status === "review" && action === "inspect" ? source : reply.target
  const form = raw ? JSON.parse(raw.replace(/^\uFEFF/, "")) : undefined
  if (raw && form?.resourceType !== "Questionnaire") throw new Error("INVALID_REPLY")
  if (draft && (mode !== "extended" || data.targetSha256 !== await sha256(reply.target)
      || section(reply.result, "questionnaire") !== reply.target || form.status !== "draft" || form.experimental !== true
      || data.manifest?.approval !== "unreviewed" || data.manifest.language !== form.language
      || typeof form.language !== "string" || form.language.toLowerCase() !== extras.language?.toLowerCase()))
    throw new Error("INVALID_REPLY")
  return { ...input, ...reply, data, form }
}
