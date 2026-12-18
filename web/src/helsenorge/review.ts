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
  | { action: "response"; source: string; response: Input }
)
type Finding = { code: string; document: string; pointer: string; severity: "warning" | "error" }
type Result = {
  status: "review" | "blocked"
  issues: Finding[]
  policy: { id: string; version: string }
  task?: {
    route: string
    taskPointer?: string
    focusPointer?: string
    variants?: { pointer: string; language?: string; focusMatch: boolean }[]
  }
}
export type Review = Reply & Settings & {
  action: Request["action"]; source: string; mapping?: string; response?: string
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
    : "response" in request ? { response: await load(request.response) } : {}
  if (!current()) return
  const input = { action, source, date, mode, ...extras }
  const reply = await run({ op: "helsenorge", release, ...input })
  const data: Result = JSON.parse(reply.result)
  const draft = data.status === "review" && (action === "project" || action === "localize")
  if (!["review", "blocked"].includes(data.status) || !Array.isArray(data.issues)
      || !data.policy || draft !== !!reply.target) throw new Error("INVALID_REPLY")
  const raw = data.status === "review" && action === "inspect" ? source : reply.target
  const form = raw ? JSON.parse(raw.replace(/^\uFEFF/, "")) : undefined
  if (raw && form?.resourceType !== "Questionnaire") throw new Error("INVALID_REPLY")
  return { ...input, ...reply, data, form }
}
