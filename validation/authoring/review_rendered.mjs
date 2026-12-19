// node validation/authoring/review_rendered.mjs --check "$work/narrated" --activity "$work/activity/questionnaire.json"
// The reading key is independent of the bridge, structured items, answers, context and narrative writers.
import { deepStrictEqual, ok } from "node:assert/strict"
import { createHash } from "node:crypto"
import { constants, closeSync, fstatSync, lstatSync, openSync, readFileSync, readSync } from "node:fs"
import { createRequire } from "node:module"
import { dirname, join } from "node:path"

const pins = {
  original: "3fab3389586669ce74b7fd0416b6b4e26f52dd52abf7377e6289ddb86dc1db2e",
  negative: "5b39eace88c81cc61ba33bbf30575254457a36e181f8defc41dd54714c24a599",
  positive: "4bc24452f0308699de2dc014200ac5b18944b3768d3875e41940b7a6bfb08392"
}
const falsePin = "425becb2a9cc967fdd3127e46a913c4e735f8777e144ba1012686fb027d5231c"
const activityPin = "ff3f5db94482065a270b0bc21632a6efa0348bf5f6a162c15913e5d753a94eae"
const widths = [1280, 360], height = 850
const digest = bytes => createHash("sha256").update(bytes).digest("hex")
const evidence = name => JSON.parse(readFileSync(new URL(name, import.meta.url)))

// Hand-written English reading key. Compare whole visible paragraphs in occurrence order.
const interview = [
  "Synthetic family history. In progress for review only.",
  "The patient answered interview questions about themselves and their relatives. " +
    "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).",
  "Patient. Prior symptom reported? No.",
  "Relative entry 1. Historical event on 2024-05-01. Prior symptom reported? Answer withheld.",
  "Relative entry 2. Historical event on 2023-06-01. Prior symptom reported? Details absent."
]
const reading = {
  original: interview,
  negative: [...interview, "Relative entry 3. Historical event on 2025-06-12. Prior symptom reported? No."],
  positive: [...interview, "Relative entry 3. Historical event on 2025-06-12. Prior symptom reported? Yes."],
  activity: [
    "Synthetic activity interview. Draft version 1.2.0.",
    "Interview (required group)",
    "Did you walk outdoors? Required. Answer yes or no.",
    "Where did you walk? Optional text. Enabled only when the answer to the first question is yes.",
    "For review only. No clinical use."
  ]
}

function privateEntry(info) {
  return info.uid === process.getuid() && !(info.mode & 0o077)
}

function checkDirectory(path) {
  const info = lstatSync(path)
  ok(info.isDirectory() && privateEntry(info))
}

function locked(path, pin) {
  checkDirectory(dirname(path))
  const fd = openSync(path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const info = fstatSync(fd)
    ok(info.isFile() && privateEntry(info) && info.nlink === 1 && info.size <= 4096)
    const bytes = Buffer.alloc(info.size + 1)
    ok(readSync(fd, bytes) === info.size)
    const raw = bytes.subarray(0, info.size)
    ok(digest(raw) === pin)
    return raw.toString("utf8")
  } finally {
    closeSync(fd)
  }
}

// Construct every tag locally. The only variable content is ASCII prose without markup or entities.
const opening = '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">'
function fragment(lines, hidden) {
  ok(lines.every(line => /^[A-Za-z0-9 .?()-]+$/.test(line)))
  return opening + lines.map((line, i) => (i === hidden ? "<p hidden>" : "<p>") + line + "</p>").join("") + "</div>"
}

function paragraphs(raw) {
  const { div } = JSON.parse(raw).text
  const lines = div.slice((opening + "<p>").length, -"</p></div>".length).split("</p><p>")
  ok(fragment(lines) === div)
  return lines
}

function prepare(folder, questionnaire) {
  checkDirectory(folder)
  const raw = {}
  for (const [name, pin] of Object.entries(pins)) raw[name] = locked(join(folder, name, "response.json"), pin)
  ok(evidence("./activity-narrative.json").copySha256 === activityPin)
  const activity = paragraphs(locked(questionnaire, activityPin))
  // Reproduce the exact misleading response accepted in the English-fragment HL7 run.
  const misleading = raw.original.replace("Answer withheld.", "No.")
  const previous = evidence("./narrative-standards.json")
  for (const [name, pin] of Object.entries(pins)) ok(previous.sha256[name]["response.json"] === pin)
  ok(digest(misleading) === falsePin && previous.falseSummarySha256 === falsePin)
  deepStrictEqual(previous.englishLinkedR4["false-summary"], ["All OK"])
  const original = paragraphs(raw.original)
  const positive = paragraphs(raw.positive)
  const swapped = [...original]
  swapped[3] = original[3].replace("Answer withheld", "Details absent")
  swapped[4] = original[4].replace("Details absent", "Answer withheld")
  const flipped = [...positive]
  flipped[2] = positive[2].replace("No.", "Yes.")
  flipped[5] = positive[5].replace("Yes.", "No.")
  return [
    { name: "original", lines: original, sha256: pins.original },
    { name: "negative", lines: paragraphs(raw.negative), sha256: pins.negative },
    { name: "positive", lines: positive, sha256: pins.positive },
    { name: "activity", lines: activity, sha256: activityPin },
    { name: "false-summary", lines: paragraphs(misleading), against: "original", differences: [4] },
    { name: "swapped-missingness", lines: swapped, against: "original", differences: [4, 5] },
    { name: "swapped-answers", lines: flipped, against: "positive", differences: [3, 6] },
    { name: "wrong-respondent", lines: original.map(s => s.replace("The patient answered", "The relatives answered")),
      against: "original", differences: [2] },
    { name: "closed-end", lines: original.map(s => s.replace("exclusive", "inclusive")),
      against: "original", differences: [2] },
    { name: "wrong-event", lines: original.map(s => s.replace("2024-05-01", "2023-06-01")),
      against: "original", differences: [4] },
    // Keep every word in the DOM. Only a check of the rendered document will catch this omission.
    { name: "concealed-entry", lines: original, hidden: 4, against: "original", differences: [5] },
    { name: "optional-group", lines: activity.map(s => s.replace("required group", "optional group")),
      against: "activity", differences: [2] },
    { name: "optional-first-question", lines: activity.map(s => s.replace("Required.", "Optional.")),
      against: "activity", differences: [3] },
    { name: "mandatory-location", lines: activity.map(s => s.replace("Optional text", "Required text")),
      against: "activity", differences: [4] },
    { name: "inverted-condition", lines: activity.map(s => s.replace("question is yes.", "question is no.")),
      against: "activity", differences: [4] }
  ]
}

const shell = '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
  '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; base-uri \'none\'; form-action \'none\'">' +
  '</head><body>'

async function inspect(page, { name, lines, hidden, against, differences = [], sha256 }) {
  await page.setContent(shell + fragment(lines, hidden) + "</body></html>")
  const expected = reading[against ?? name]
  let observation
  for (const width of widths) {
    step = "visible paragraphs for " + name + " at " + width + "px"
    await page.setViewportSize({ width, height })
    const text = await page.locator("body").innerText()
    const visible = text.split("\n\n")
    const paragraphs = await page.locator("p:visible").all()
    ok(paragraphs.length === visible.length && visible.length === lines.length - Number(hidden !== undefined))
    let bottom = 0
    for (const paragraph of paragraphs) {
      const box = await paragraph.boundingBox()
      ok(box && box.x >= 0 && box.width > 0 && box.x + box.width <= width && box.y >= bottom && box.height > 0)
      bottom = box.y + box.height
    }
    ok(bottom <= height)
    const mismatches = []
    for (let i = 0; i < Math.max(expected.length, visible.length); i++) {
      if (visible[i] !== expected[i]) mismatches.push(i + 1)
    }
    deepStrictEqual(mismatches, differences)
    const result = { innerTextSha256: digest(text), visibleParagraphs: visible.length, mismatchedParagraphs: mismatches }
    if (observation) deepStrictEqual(result, observation)
    observation = result
  }
  return against ? { comparedWith: against, ...observation } : { sha256, ...observation }
}

async function review(browser, trials) {
  const context = await browser.newContext({
    javaScriptEnabled: false, offline: true, serviceWorkers: "block", acceptDownloads: false
  })
  let requests = 0
  context.on("request", () => { requests++ })
  await context.route("**/*", route => route.abort())
  const page = await context.newPage()
  page.setDefaultTimeout(10000)
  const cases = {}, controls = {}
  for (const trial of trials) {
    step = "rendering of " + trial.name
    const results = trial.against ? controls : cases
    results[trial.name] = await inspect(page, trial)
  }
  step = "offline browser isolation"
  await context.close()
  ok(requests === 0)
  return {
    scope: "Synthetic English text.div only, three family responses and one activity draft",
    clinicalApproval: false, semanticEquivalence: "not-assessed", behaviouralEquivalence: "not-assessed",
    browser: "Chromium", widths, height, pageJavaScript: false, requests,
    comparison: "Complete ordered paragraphs from body.innerText against a hand-written reading key",
    familyReading: [
      "The index patient answered about themselves and all relative entries. The interview is in progress.",
      "History starts on 2023-01-01 inclusive and ends on 2026-03-01 exclusive.",
      "For their own prior symptom, the patient answered No.",
      "Relative entry 1 has a historical event on 2024-05-01. The answer was withheld.",
      "Relative entry 2 has a historical event on 2023-06-01. Details were absent.",
      "Only the longer summaries cover relative entry 3 and its historical event on 2025-06-12. " +
        "The index patient answered No in the negative case and Yes in the positive case."
    ],
    activityReading: [
      "Version 1.2.0 is a draft for review only. The interview group is required.",
      "The outdoor walking question requires a yes or no answer.",
      "The location is optional text, enabled only after yes. The summary gives no answers."
    ],
    cases, falseSummarySha256: falsePin, controls
  }
}

let browser
let step = "private staged files and synthetic resource pins"
try {
  const [mode, folder, option, questionnaire] = process.argv.slice(2)
  ok(process.argv.length === 6 && ["--check", "--report"].includes(mode) && option === "--activity")
  const trials = prepare(folder, questionnaire)
  step = "local Playwright and Chromium"
  const { chromium } = createRequire(new URL("../../web/package.json", import.meta.url))("@playwright/test")
  browser = await chromium.launch({ executablePath: process.env.BRIDGE_CHROMIUM,
    args: ["--host-resolver-rules=MAP * ~NOTFOUND"] })
  step = "visible English paragraphs and adverse controls"
  const results = await review(browser, trials)
  if (mode === "--report") {
    console.log(JSON.stringify(results, null, 2))
  } else {
    step = "recorded presentation evidence"
    deepStrictEqual(results, evidence("./rendered-review.json"))
    console.log(Object.keys(results.cases).length + " summaries matched and " + Object.keys(results.controls).length +
      " alterations were detected in Chromium " + browser.version())
  }
} catch {
  console.error("Rendered review failed. Check " + step + ".")
  process.exitCode = 1
} finally {
  await browser?.close()
}
