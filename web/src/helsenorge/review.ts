import { example, readFile, run, type Reply } from "../api"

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
type Result = {
  status: "review" | "blocked"
  action: Request["action"]
  release: string
  sourceSha256: string
  reExportSha256?: string
  issues: Finding[]
  policy: { id: string; version: string }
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

async function sha256(raw: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw))
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("")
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
  const draft = data.status === "review" && (action === "project" || action === "localize")
  if (data.action !== action || data.release !== release
      || !["review", "blocked"].includes(data.status) || !Array.isArray(data.issues)
      || !data.policy || draft !== !!reply.target) throw new Error("INVALID_REPLY")
  if (action === "authoring" && (!extras.reExport || data.sourceSha256 !== await sha256(source)
      || data.reExportSha256 !== await sha256(extras.reExport) || "questionnaire" in data || "targetSha256" in data))
    throw new Error("INVALID_REPLY")
  const raw = data.status === "review" && action === "inspect" ? source : reply.target
  const form = raw ? JSON.parse(raw.replace(/^\uFEFF/, "")) : undefined
  if (raw && form?.resourceType !== "Questionnaire") throw new Error("INVALID_REPLY")
  return { ...input, ...reply, data, form }
}
