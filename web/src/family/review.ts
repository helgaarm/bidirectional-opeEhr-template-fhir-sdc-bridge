import { section } from "../files.ts"
import { events, labels, type Request } from "./model.ts"

export type Review = { request: Request; raw: string }

// These reviewed definitions and manifests are invariant across all interviews.
const scope = {
  date: "2026-12-19",
  modelFileSha256: "180c7ca905421852733193033d193c9e58ed023f42f72be31e8601750e2f33d4",
  executionTemplateSha256: "bc98367f6d128f9b66b2216f800a67227bcf5cb57357be6877d38ea5c040736f",
  definitionSha256: "36527a723da9915493cce8ca75354da162368cb0249094f70544833db7a2ae0e",
  questionnaireSha256: "bd9ebb376ff99b6335a22df07c83b2e4fad24447a78df6846e4aa5bebda432c7",
  optSha256: "009eefb403fa18bd3c33aa978ad05f4eb0fe7abe7dbf47ffc3eac50241a1534e",
  sdcManifestSha256: "d34856b1482b191934d9cfeb8bd8637ec24aee4905f91d85060dbe5916be9da2",
  optManifestSha256: "de9d4aa16445985e2fd5f5319e1316b72b245c76d7027a22fce00c0645c03d56",
  transferPolicy: "absence-narrative/1.0.0", mode: "extended", bidirectionalReplay: true,
  externalValidation: "not-run-in-core", recordValidation: "independent-check-required",
  verifiedClinicalBindings: 0, standaloneEquivalent: false, sourceReconstruction: false,
  semanticEquivalence: "not-assessed", behaviouralEquivalence: "not-assessed",
}

export function matchesScope(report: Record<string, unknown>) {
  return Object.entries(scope).every(([key, value]) => report[key] === value)
}

function same(left: unknown, right: unknown): boolean {
  if (left === right) return true
  if (!left || !right || typeof left !== "object" || typeof right !== "object") return false
  return Array.isArray(left) === Array.isArray(right)
    && Object.keys(left).length === Object.keys(right).length
    && Object.entries(right).every(([key, value]) => Object.hasOwn(left, key) && same(Reflect.get(left, key), value))
}

// Check the returned sample independently of the echoed choices. Native rows
// alone cannot distinguish two people who reported the same symptom.
export function matchesSample(sample: unknown, { personal, relatives }: Request) {
  const shared = { respondent: "index", provenance: "interview" }
  const occurrences: unknown[] = [
    { id: "interview", clinicalId: "history", collectionPresent: true,
      context: { ...shared, eventId: "event-index", subjectId: "index", subjectRole: "patient",
        effective: { start: "2023-01-01", end: "2026-03-01" } } },
    { id: "own", clinicalId: "personal", parentId: "interview", booleanValue: personal === "yes" },
  ]
  for (const { id, choice } of relatives) {
    const parentId = "family-" + id
    occurrences.push({ id: parentId, clinicalId: "family", parentId: "interview", collectionPresent: choice !== "absent",
      context: { ...shared, eventId: "event-relative-" + id, subjectId: "relative-" + id, subjectRole: "relative",
        effective: { at: events[id].date } } })
    if (choice === "absent") continue
    const value = choice === "withheld"
      ? { absentReason: { code: "withheld", system: "urn:example:synthetic-absence", version: "1" } }
      : { booleanValue: choice === "yes" }
    occurrences.push({ id: events[id].field, clinicalId: "related", parentId, ...value })
  }
  return same(sample, { schemaVersion: "0.3.0", modelId: "family-history", modelVersion: "1.0.0", occurrences,
    clinicalSha256: "9dea338efe59bea77989c0ff77aecb59900e82c38dfaa3d506f8262146d6a4ef" })
}

// Check one selected child per relative in both outputs. A refreshed digest
// cannot make a false marker or a different clinical answer match the request.
export function matchesAnswers(fhir: unknown, rm: unknown, { personal, relatives }: Request) {
  const item = (linkId: string, valueBoolean: boolean) => ({ linkId, answer: [{ valueBoolean }] })
  const name = (value: string) => ({ _type: "DV_TEXT", value })
  const element = (id: string, label: string, value: boolean) => ({
    _type: "ELEMENT", archetype_node_id: id, name: name(label), value: { _type: "DV_BOOLEAN", value },
  })
  const fields = {
    yes: ["related", "at0005", "Prior symptom", true],
    no: ["related", "at0005", "Prior symptom", false],
    withheld: ["bridge-reason-1", "at0007", "[Bridge] Absence reason 1: withheld", true],
    absent: ["bridge-absent", "at0006", "[Bridge] Details collection absent", true],
  } as const
  const children: unknown[] = [item("personal", personal === "yes")]
  const values: unknown[] = [element("at0003", "Prior symptom", personal === "yes")]
  for (const { choice } of relatives) {
    const [link, node, label, value] = fields[choice]
    children.push({ linkId: "family", item: [item(link, value)] })
    values.push({ _type: "CLUSTER", archetype_node_id: "at0004", name: name("A relative"),
      items: [element(node, label, value)] })
  }
  return same(fhir, [{ linkId: "history", item: children }])
    && same(rm, [{ _type: "CLUSTER", archetype_node_id: "at0002", name: name("Reported history"), items: values }])
}

// Compare inert text only. Neither display nor derive answers from supplied markup.
function narrative({ personal, relatives }: Request) {
  return '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">' +
    "<p>Synthetic family history. In progress for review only.</p>" +
    "<p>The patient answered interview questions about themselves and their relatives. " +
    "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).</p>" +
    "<p>Patient. Prior symptom reported? " + labels[personal] + ".</p>" +
    relatives.map(({ id, choice }, index) => "<p>Relative entry " + (index + 1) +
      ". Historical event on " + events[id].date + ". Prior symptom reported? " + labels[choice] + ".</p>").join("") + "</div>"
}

async function sha256(raw: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(raw))
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, "0")).join("")
}

export async function verifyReview(raw: string, sent: Request): Promise<Review> {
  const data = JSON.parse(raw)
  const { request, questionnaire, response, composition, execution, report } = data
  if (data.policy !== sent.policy || data.status !== "review" || data.clinicalApproval !== false
      || !same(request, sent) || !matchesSample(data.sample, sent)
      || !matchesScope(report)
      || questionnaire.resourceType !== "Questionnaire" || questionnaire.status !== "draft"
      || questionnaire.language !== "en" || response.resourceType !== "QuestionnaireResponse"
      || response.status !== "in-progress" || response.language !== "en" || response.text.status !== "additional"
      || response.text.div !== narrative(sent) || response.questionnaire !== questionnaire.url + "|" + questionnaire.version
      || composition._type !== "COMPOSITION" || !Array.isArray(composition.content) || composition.content.length !== 1
      || !same(composition.content[0].subject, { _type: "PARTY_SELF" })
      || !matchesAnswers(response.item, composition.content[0].data.items, sent)
      || execution.indexSubjectId !== "index" || execution.sampleSha256 !== report.sampleSha256
      || execution.definitionSha256 !== report.definitionSha256) {
    throw new Error("INVALID_REPLY")
  }
  // A substituted subject or composer can pass both native validators. Bind all
  // fixed headers independently of any digests sent by the worker. Exclude only
  // the variable parts already checked above. Never change the downloaded bytes.
  const fixed = structuredClone({ execution, response, composition })
  delete fixed.execution.sampleSha256
  delete fixed.response.item
  delete fixed.response.text
  delete fixed.composition.content[0].data.items
  if (await sha256(JSON.stringify(fixed)) !== "1c449abc6f8639dc6875e30f35ea32265d43056436faaecebdb14b38e222603a") {
    throw new Error("INVALID_REPLY")
  }
  const rows = data.sample.occurrences.map(({ id, context }: { id: string; context?: unknown }) =>
    context ? { id, context } : { id })
  for (const format of ["sdc", "opt"]) {
    const nativeSha256 = format === "sdc" ? report.responseSha256 : report.compositionSha256
    if (!same(data[format + "Context"], { schemaVersion: "1.0.0", policy: "absence-sample/1.0.0",
      format, rows, nativeSha256, manifestSha256: report[format + "ManifestSha256"], sampleSha256: report.sampleSha256 })) {
      throw new Error("INVALID_REPLY")
    }
  }

  // Check the local receipt against the original sections. Keep XHTML inert
  // and retain the exact result, including the identity and execution evidence.
  const parts = ["model", "sample", "execution", "questionnaire", "response", "opt", "composition",
    "sdcManifest", "sdcContext", "optManifest", "optContext"]
  await Promise.all(parts.map(async key => {
    const expected = report[(key === "model" ? "definition" : key) + "Sha256"]
    if (await sha256(key === "opt" ? data.opt : section(raw, key)) !== expected) throw new Error("INVALID_REPLY")
  }))
  return { request, raw }
}
