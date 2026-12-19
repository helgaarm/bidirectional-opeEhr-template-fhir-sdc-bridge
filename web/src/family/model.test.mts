import { deepEqual, equal, ok } from "node:assert/strict"
import { readFileSync } from "node:fs"
import { test } from "node:test"
import {
  blank, example, move, nextRelative, personalChoices, relativeChoices, submission, type Draft,
} from "./model.ts"
import { matchesSample } from "./review.ts"

const fixture = (name: string) => JSON.parse(readFileSync(new URL("../../../examples/" + name, import.meta.url), "utf8"))
const policy = "family-interview/1.0.0"

test("a fresh interview, cleared choice and newly added person are all incomplete", () => {
  const fresh = blank()
  deepEqual(fresh, { relatives: [{ id: "a" }, { id: "b" }] })
  equal(submission(fresh), undefined)
  const draft = example()
  equal(submission({ ...draft, personal: undefined }), undefined)
  draft.relatives[1].choice = undefined
  equal(submission(draft), undefined)
  const id = nextRelative(draft)
  equal(id, "c")
  const added = example()
  added.relatives.push({ id: id! })
  equal(nextRelative(added), undefined)
  equal(submission(added), undefined)
  added.relatives[2].choice = "no"
  deepEqual(submission(added), fixture("family-interview/choices.json"))
})

test("a negative answer, withheld answer and absent details follow the person when moved", () => {
  const draft = example()
  draft.relatives.push({ id: "c", choice: "no" })
  const reversed = move(move(move(draft, 0, 1), 2, -1), 1, -1)
  deepEqual(submission(reversed), { policy, personal: "no", relatives: [
    { id: "c", choice: "no" }, { id: "b", choice: "absent" }, { id: "a", choice: "withheld" },
  ] })
  equal(move(reversed, 0, -1), reversed)
  equal(move(reversed, 2, 1), reversed)
  deepEqual(submission(draft), fixture("family-interview/choices.json"))
  reversed.relatives.splice(1, 1)
  equal(nextRelative(reversed), "b")
})

test("the request carries only one choice per person and excludes unsupported states", () => {
  deepEqual(personalChoices, ["yes", "no"])
  deepEqual(relativeChoices, ["yes", "no", "withheld", "absent"])
  for (const personal of personalChoices) {
    for (const choice of relativeChoices) {
      const relatives: Draft["relatives"] = [{ id: "b", choice }]
      deepEqual(submission({ personal, relatives }), { policy, personal, relatives })
    }
  }
  const entry = { id: "a", choice: "no" }
  for (const relatives of [[], [entry, entry], [entry, { ...entry, choice: "yes" }], [{ ...entry, id: "d" }],
    [{ ...entry, choice: false }], [{ ...entry, choice: "unknown" }], [{ ...entry, choice: null }]]) {
    equal(submission({ personal: "yes", relatives } as Draft), undefined)
  }
  for (const personal of ["withheld", "absent", false, null]) {
    equal(submission({ ...example(), personal } as Draft), undefined)
  }
})

test("the original sample must match every person, date, parent link, answer and reason", () => {
  const sample = fixture("clinical-samples/family-history.json")
  const sent = submission(example())!
  ok(matchesSample(sample, sent))
  equal(matchesSample(sample, submission(move(sent, 0, 1))!), false)
  for (const [index, change] of [
    [1, { booleanValue: true }],
    [2, { context: { ...sample.occurrences[2].context, respondent: "relative-a" } }],
    [2, { context: { ...sample.occurrences[2].context, effective: { at: "2023-06-01" } } }],
    [3, { parentId: "family-b" }],
    [3, { booleanValue: false }],
    [3, { absentReason: { ...sample.occurrences[3].absentReason, version: "2" } }],
    [4, { collectionPresent: true }],
  ] as const) {
    const altered = structuredClone(sample)
    Object.assign(altered.occurrences[index], change)
    equal(matchesSample(altered, sent), false)
  }
  sample.occurrences.push({ id: "answer-b", parentId: "family-b", clinicalId: "related", booleanValue: false })
  equal(matchesSample(sample, sent), false)
})
