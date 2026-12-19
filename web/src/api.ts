export type Reply = { result: string; target: string; explanation: string }

export async function sha256(raw: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw))
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("")
}

async function local(path: string, init: RequestInit = {}) {
  const response = await fetch("/api/v1/" + path, {
    ...init, cache: "no-store", credentials: "omit", mode: "same-origin", redirect: "error",
    signal: AbortSignal.timeout(200_000),
  }).catch(() => { throw new Error("LOCAL_CONNECTION_FAILED") })
  if (!response.ok) {
    const reason = (await response.json().catch(() => null))?.error
    throw new Error(typeof reason === "string" && /^[A-Z0-9_]{3,70}$/.test(reason) ? reason : "SERVICE_ERROR")
  }
  return response
}

let queue = Promise.resolve()

export function run(command: Record<string, unknown>): Promise<Reply> {
  const request = queue.then(() => post(command))
  queue = request.then(() => {}, () => {})
  return request
}

async function post(command: Record<string, unknown>): Promise<Reply> {
  const reply = await (await local("run", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Bridge-Request": "1" },
    body: JSON.stringify(command),
  })).json()
  if (!reply || !["result", "target", "explanation"].every(k => typeof reply[k] === "string")) {
    throw new Error("INVALID_REPLY")
  }
  return reply
}

export async function formatsEnabled(): Promise<boolean> {
  return (await (await local("health")).json()).formats === true
}

export async function example(key: string): Promise<string> {
  if (!/^[a-z0-9-]+$/.test(key)) throw new Error("INVALID_KEY")
  return decode(await (await local("examples/" + key)).arrayBuffer())
}

function decode(bytes: ArrayBuffer): string {
  try {
    return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes)
  } catch {
    throw new Error("INVALID_UTF8")
  }
}

export async function readFile(file: File, limit = 256 * 1024): Promise<string> {
  if (!file.size || file.size > limit) throw new Error("INPUT_LIMIT")
  return decode(await file.arrayBuffer())
}

export function download(filename: string, raw: string): void {
  const url = URL.createObjectURL(new Blob([raw], { type: "application/octet-stream" }))
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 10000)
}
