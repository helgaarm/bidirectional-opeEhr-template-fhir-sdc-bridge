import { formats, type Conversion } from "./workspace.ts"

export type Asset = { title: string; filename: string; raw: string }

// Extract top-level objects directly from the trusted, compact conversion result.
// Keep number lexemes intact, including scale and values beyond JS safe integers.
export function section(result: string, key: string) {
  let depth = 0
  let start = -1
  for (let i = 0; i < result.length; i++) {
    const c = result[i]
    if (c === '"') {
      const from = i++
      while (i < result.length && result[i] !== '"') {
        if (result[i] === "\\") i++
        i++
      }
      if (depth === 1 && result.slice(from + 1, i) === key && result[i + 1] === ':') start = i + 2
    } else if (c === "{" || c === "[") depth++
    else if (c === "}" || c === "]") {
      if (--depth === 1 && start !== -1) return result.slice(start, i + 1)
    }
  }
  throw new Error("INVALID_RESULT_SECTION")
}

export function display(raw: string) {
  if (!raw.trimStart().startsWith("{") || raw.includes("\n") || raw.length > 500000) return raw
  let indent = 0
  return raw.replace(/"(?:[^"\\]|\\.)*"|[{}[:,\]]/g, c => {
    if (c.startsWith('"')) return c
    if (c === ":") return ": "
    if (c === "}" || c === "]") return "\n" + "  ".repeat(--indent) + c
    if (c !== ",") indent++
    return c + "\n" + "  ".repeat(indent)
  })
}

export function assets(w: Conversion, response?: string | null): Asset[] {
  const ext = { wt: "json", fhir: "json", adl14: "adl", adl2: "adls", opt14: "xml", opt2: "opt", oet: "oet" }
  const files = [{ title: "Source " + formats[w.format], filename: "source." + ext[w.format], raw: w.source }]
  if (w.target) files.push(w.format === "fhir"
    ? { title: "Draft operational template", filename: "draft-opt.xml", raw: w.target }
    : { title: "FHIR Questionnaire", filename: "questionnaire.json", raw: w.target })
  for (const [key, title] of [["manifest", "Mapping manifest"], ["report", "Conversion report"], ["canonical", "Canonical model"]]) {
    files.push({ title, filename: key + ".json", raw: section(w.result, key) })
  }
  files.push({ title: "Complete result", filename: "conversion.json", raw: w.result },
    { title: "Readable report", filename: "report.md", raw: w.explanation })
  if (w.dependency) files.push({ title: "Archetype dependency", filename: "dependency.adl", raw: w.dependency })
  if (w.expressionSource) files.push({ title: "Synthetic SDC session", filename: "session.json", raw: w.expressionSource })
  if (response) files.push({ title: "Draft QuestionnaireResponse", filename: "questionnaire-response.json", raw: response })
  return files
}
