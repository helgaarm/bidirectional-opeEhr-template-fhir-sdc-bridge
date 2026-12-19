import { equal, ok } from "node:assert/strict"
import { createHash } from "node:crypto"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import { example, submission } from "./model.ts"
import { matchesAnswers, matchesScope } from "./review.ts"

const read = (path: string) => readFileSync(new URL("../../../" + path, import.meta.url), "utf8")
const reference = JSON.parse(read("validation/authoring/family-review.json"))

test("only reviewed native definitions, manifest pins and review-only claims match the scope", () => {
  const manifest = (format: string) =>
    createHash("sha256").update(read("examples/absence-manifests/" + format + ".json")).digest("hex")
  const report = {
    date: reference.date,
    modelFileSha256: createHash("sha256").update(read("examples/clinical-models/family-history.json")).digest("hex"),
    executionTemplateSha256: createHash("sha256").update(read("examples/absence-execution/family-history.json")).digest("hex"),
    definitionSha256: JSON.parse(read("examples/absence-execution/family-history.json")).definitionSha256,
    questionnaireSha256: reference.inputs["family-history.json"], optSha256: reference.inputs["family-history.opt"],
    sdcManifestSha256: manifest("sdc"), optManifestSha256: manifest("opt"),
    transferPolicy: "absence-narrative/1.0.0", mode: "extended", bidirectionalReplay: true,
    externalValidation: "not-run-in-core", recordValidation: "independent-check-required",
    verifiedClinicalBindings: 0, standaloneEquivalent: false, sourceReconstruction: false,
    semanticEquivalence: reference.semanticEquivalence, behaviouralEquivalence: reference.behaviouralEquivalence,
  }
  ok(matchesScope(report))
  for (const [key, value] of Object.entries(report)) {
    const changed = key.endsWith("Sha256") ? "0".repeat(64) : typeof value === "boolean" ? !value : "approved"
    equal(matchesScope({ ...report, [key]: changed }), false, key)
  }
})

test("the two reported alternatives require exactly one true marker in each native history", () => {
  const sent = submission(example())!
  const entries = sent.relatives.map(({ id }) => reference.relatives[id])
  const name = (value: string) => ({ _type: "DV_TEXT", value })
  const fhir = [{ linkId: "history", item: [
    { linkId: "personal", answer: [{ valueBoolean: reference.patientBoolean }] },
    ...entries.map(row => ({ linkId: "family", item: [{ linkId: row.link, answer: [{ valueBoolean: row.value }] }] })),
  ] }]
  const native = [{ _type: "CLUSTER", archetype_node_id: "at0002", name: name("Reported history"), items: [
    { _type: "ELEMENT", archetype_node_id: "at0003", name: name("Prior symptom"),
      value: { _type: "DV_BOOLEAN", value: reference.patientBoolean } },
    ...entries.map(row => ({ _type: "CLUSTER", archetype_node_id: "at0004", name: name("A relative"),
      items: [{ _type: "ELEMENT", archetype_node_id: row.node, name: name(row.label),
        value: { _type: "DV_BOOLEAN", value: row.value } }] })),
  ] }]
  ok(matchesAnswers(fhir, native, sent))
  for (const i of [1, 2]) {
    const changed = structuredClone(fhir)
    const group = changed[0].item[i]
    if (!("item" in group)) throw new Error("Missing family group")
    group.item[0].answer[0].valueBoolean = false
    equal(matchesAnswers(changed, native, sent), false)
    group.item.splice(0)
    equal(matchesAnswers(changed, native, sent), false)

    const altered = structuredClone(native)
    const details = altered[0].items[i]
    if (!("items" in details)) throw new Error("Missing details cluster")
    details.items.push(details.items[0])
    equal(matchesAnswers(fhir, altered, sent), false)
    details.items.pop()
    details.items[0].value.value = false
    equal(matchesAnswers(fhir, altered, sent), false)
  }
})
