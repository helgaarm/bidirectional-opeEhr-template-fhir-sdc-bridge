import { readFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import { createHash } from "node:crypto"
import { expect, test, type Page } from "@playwright/test"
import { checkNotice, notice } from "./notice"

const ready = { timeout: 30_000 }
const native = { timeout: 90_000 }
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true })
const fixture = (path: string) => fileURLToPath(new URL("../../" + path, import.meta.url))
const hash = (data: string) => createHash("sha256").update(data).digest("hex")
const formats = process.env.BRIDGE_TEST_FORMATS === "1"

async function save(page: Page, name: RegExp) {
  const file = page.waitForEvent("download")
  await page.getByRole("button", { name }).click()
  return readFile(await (await file).path(), "utf8")
}

test.beforeEach(async ({ page }) => {
  await page.goto("/")
  await expect(button(page, "Form preview")).toBeEnabled(ready)
})

test("select, search and collapse the clinical tree, propose changes without rewriting the target", async ({ page }) => {
  const panel = page.getByRole("complementary", { name: "Mapping details" })
  await expect(panel).toContainText("mm[Hg]")
  await expect(panel).toContainText("QUANTITY_CONSTRAINTS_NOT_EXPORTED")
  await expect(panel).toContainText("openEHR-EHR-OBSERVATION.synthetic_blood_pressure.v1")
  await button(page, "Collapse Blood pressure").click()
  await expect(button(page, "FHIR Systolic pressure")).toHaveCount(0)
  await page.getByLabel("Search elements").fill("pulse rate")
  await expect(button(page, "FHIR Pulse rate")).toBeVisible()
  await expect(panel).toContainText("/min")
  await page.getByLabel("Search elements").clear()
  await page.getByLabel("Filter mappings").selectOption("missing")
  await expect(panel).toContainText("Body position")
  await button(page, "Propose a change").click()
  await page.getByLabel("Proposed rule or reason").fill("Keep excluded until the answer set is defined.")
  await button(page, "Save proposal").click()
  const change = JSON.parse(await save(page, /Proposals \(1\)/))
  expect(change.proposals[0]).toMatchObject({ proposedTarget: null, status: "pending" })
  await button(page, "Export").click()
  const target = await save(page, /^FHIR Questionnaire/)
  expect(hash(target)).toBe("e8faf6fb8beeccdfff861800cc97f014d834673b385046b10c9e330af7a8e719")
  expect(change.targetSha256).toBe(hash(target))
  const report = JSON.parse(await save(page, /^Conversion report/))
  const manifest = JSON.parse(await save(page, /^Mapping manifest/))
  expect(manifest.nodes).toHaveLength(14)
  expect(manifest.nodes.filter((n: { disposition: string }) => n.disposition === "projected")).toHaveLength(13)
  await page.keyboard.press("Escape")
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await checkNotice(page, report)
})

test("a blocked run clears the prior Questionnaire and previous synthetic answers", async ({ page }) => {
  await button(page, "Form preview").click()
  await page.getByLabel("Comment", { exact: true }).fill("Synthetic note")
  await expect(button(page, "Download response")).toBeEnabled()
  await button(page, "Configure").click()
  await page.getByLabel("Conversion mode").selectOption("strict")
  await button(page, "Convert").click()
  await expect(page.getByRole("heading", { name: "Conversion blocked" })).toBeVisible(ready)
  await expect(button(page, "Form preview")).toBeDisabled()
  await page.getByLabel("Filter findings").fill("quantity")
  await expect(page.locator(".report").getByText("QUANTITY_CONSTRAINTS_NOT_EXPORTED", { exact: true }).first()).toBeVisible()
  await button(page, "Export").click()
  await expect(page.getByRole("button", { name: /^FHIR Questionnaire|Draft QuestionnaireResponse/ })).toHaveCount(0)
  const report = JSON.parse(await save(page, /^Conversion report/))
  expect(report.status).toBe("blocked")
  await button(page, "Close").click()
  await checkNotice(page, report)
  expect(report.coverage.semantic.status).toBe("not-assessed")
  expect(report.coverage.structural.projected).toBe(0)
})

test("upload an independent form, select R4 explicitly, inspect and export its exact draft OPT", async ({ page }) => {
  const source = fixture("examples/reverse/inputs/medication-intake.json")
  await button(page, "Import").click()
  await page.getByLabel("Model file").setInputFiles(source)
  await expect(page.getByLabel("Source format")).toHaveValue("fhir")
  await expect(button(page, "Convert")).toBeDisabled()
  await page.getByLabel("Source FHIR release").selectOption("4.0.1")
  await page.getByLabel("Report date").fill("2026-12-18")
  await button(page, "Check input").click()
  await expect(page.getByRole("status")).toContainText("Local reader accepted", ready)
  await button(page, "Convert").click()
  await expect(button(page, "FHIR Current medicines")).toBeVisible(ready)
  const optional = button(page, "openEHR How do you take this medicine?")
  await expect(optional).toContainText("0..1")
  await optional.click()
  await expect(page.getByRole("complementary", { name: "Mapping details" })).toContainText("Value occurrences1..1")
  await button(page, "Source & target").click()
  await expect(page.locator(".sources pre").last()).toContainText("schemas.openehr.org/v1")
  await page.getByLabel("Compare with source").selectOption({ label: "Mapping manifest" })
  await expect(page.locator(".sources pre").last()).toContainText("current-use")
  await button(page, "Export").click()
  expect(await save(page, /^Source Questionnaire/)).toBe(await readFile(source, "utf8"))
  const draft = await save(page, /^Draft operational template/)
  const result = JSON.parse(await save(page, /^Complete result/))
  expect(result.opt.sha256).toBe(hash(draft))
  expect(result.opt.status).toBe("draft")
  if (!formats) await expect(page.getByRole("button", { name: /^Generate candidate archetype/ })).toBeDisabled()
  await button(page, "Close").click()
  await checkNotice(page, result.report)
  await button(page, "Round trip").click()
  if (!formats) await expect(button(page, "Run round trip")).toBeDisabled()
})

test("edited absence markers block the generic preview even after the canonical changes", async ({ page }) => {
  const source = { resourceType: "Questionnaire", status: "draft", language: "en", title: "Edited interview",
    url: "https://example.org/edited", item: [
      { type: "boolean", linkId: "own", text: "Prior symptom" },
      { type: "group", linkId: "relative", text: "Relative", repeats: true, item: [
        { type: "boolean", linkId: "bridge-absent", text: "Changed label" }] }] }
  await button(page, "Import").click()
  await page.getByLabel("Model file").setInputFiles({ name: "edited.json", mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(source)) })
  await page.getByLabel("Source FHIR release").selectOption("4.0.1")
  await button(page, "Convert").click()
  await expect(page.getByRole("dialog")).toHaveCount(0, ready)
  await button(page, "Form preview").click()
  const preview = page.getByRole("region", { name: "Questionnaire preview" })
  await expect(preview).toContainText("Absence choices require a verified mapping")
  await expect(preview.getByRole("radio")).toHaveCount(0)
  await expect(button(page, "Download response")).toBeDisabled()
  await button(page, "Family history").click()
  await expect(page.getByRole("radio", { checked: true })).toHaveCount(0)
  await expect(button(page, "Download review")).toBeDisabled()
})

test("duplicate JSON, oversized files and local refusal cannot replace the previous workspace", async ({ page }) => {
  const requests: string[] = []
  page.on("request", r => requests.push(r.url()))
  await button(page, "Import").click()
  const file = page.getByLabel("Model file")
  await file.setInputFiles({ name: "too-large.json", mimeType: "application/json", buffer: Buffer.alloc(1048577) })
  await expect(page.getByRole("alert")).toContainText("INPUT_LIMIT")
  await file.setInputFiles({ name: "invalid.json", mimeType: "application/json",
    buffer: Buffer.from('{"templateId":"one","templateId":"two","tree":{}}') })
  await button(page, "Convert").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_JSON", ready)
  expect(requests.every(url => url === "http://127.0.0.1:4184/api/v1/run")).toBeTruthy()
  await button(page, "Close").click()
  await expect(button(page, "openEHR Vital signs")).toBeVisible()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test("fresh return request receives only the draft and exposes actual changed constraints", async ({ page }) => {
  await button(page, "Round trip").click()
  const request = page.waitForRequest(r => r.method() === "POST")
  await button(page, "Run round trip").click()
  const sent = (await request).postDataJSON()
  expect(Object.keys(sent).sort()).toEqual(["date", "format", "mode", "op", "release", "source"])
  expect(JSON.parse(sent.source).resourceType).toBe("Questionnaire")
  await expect(page.getByText("Aligned nodes", { exact: false })).toContainText("13 / 14", ready)
  await page.getByRole("button", { name: /Systolic pressure changed/i }).click()
  await expect(page.getByRole("rowheader", { name: /answerOccurrences/ })).toBeVisible()
  const diff = JSON.parse(await save(page, /Differences JSON/))
  expect(diff.counts).toMatchObject({ aligned: 13, sourceOnly: 1, returnOnly: 11 })
  expect(await save(page, /Returned OPT/)).toContain("schemas.openehr.org/v1")
  await checkNotice(page, JSON.parse(await save(page, /Return report/)).report)
})

test("an altered warning cannot replace the workspace or supply a return report", async ({ page }) => {
  await page.route("**/api/v1/run", async route => {
    const reply = await (await route.fetch()).json()
    const data = JSON.parse(reply.result)
    data.report.operationOutcome.issue[0].details.text = "<b>Untrusted notice</b>"
    await route.fulfill({ json: { ...reply, result: JSON.stringify(data) } })
  })
  await button(page, "Configure").click()
  await button(page, "Convert").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY", ready)
  await button(page, "Close").click()
  await expect(notice(page)).toBeVisible()
  await button(page, "Round trip").click()
  await button(page, "Run round trip").click()
  await expect(page.getByRole("alert")).toContainText("could not convert", ready)
  await expect(page.getByRole("button", { name: /Return report|Returned OPT/ })).toHaveCount(0)
  await expect(page.locator("body")).not.toContainText("Untrusted notice")
})

test("phone keyboard and pointer navigation, versioned profile and XML output", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await button(page, "FHIR Diastolic pressure").focus()
  await page.keyboard.press("Enter")
  await expect(page.getByRole("heading", { name: "Diastolic pressure" })).toBeInViewport()
  await button(page, "Import").click()
  await page.getByLabel("Model file").setInputFiles(fixture("examples/formats/fhir/intake-r5.json"))
  await expect(page.getByLabel("Source FHIR release")).toHaveValue("5.0.0")
  await button(page, "Convert").click()
  await expect(page.getByRole("heading", { name: "Planning your appointment" })).toBeVisible(ready)
  await expect(notice(page)).toBeVisible()
  await button(page, "Source & target").click()
  await expect(page.locator(".sources pre").last()).toContainText("schemas.openehr.org/v1")
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
})

test("native reader, translated ADL2 label selection and optional R4B", async ({ page }) => {
  await button(page, "Model library").click()
  const buttonADL = button(page, "Open Bench check")
  if (!formats) {
    await expect(buttonADL).toBeDisabled()
    return
  }
  test.slow()
  await buttonADL.click()
  await expect(button(page, "Configure")).toBeEnabled(native)
  await button(page, "Configure").click()
  await page.getByLabel("Target language").fill("nb")
  await page.getByLabel("Target FHIR release").selectOption("4.3.0")
  await button(page, "Convert").click()
  await expect(page.getByRole("dialog")).toHaveCount(0, native)
  await button(page, "Export").click()
  const result = JSON.parse(await save(page, /^Complete result/))
  expect(result.report.target.version).toBe("4.3.0")
  expect(result.questionnaire.language).toBe("nb")
  await button(page, "Close").click()
  await checkNotice(page, result.report)
})

if (formats) test("Archie checks the R4 candidate, and the OPT reader returns a new Questionnaire", async ({ page }) => {
  test.slow()
  await button(page, "Model library").click()
  await button(page, "Open Medicines you take").click()
  await button(page, "Export").click(ready)
  await page.getByRole("button", { name: /Generate candidate/ }).click()
  await expect(page.getByRole("button", { name: /Download candidate/ })).toBeVisible(native)
  const adl = await save(page, /Download candidate/)
  expect(adl).toBe(await readFile(fixture("validation/archetype/intake.adls"), "utf8"))
  await button(page, "Close").click()
  await button(page, "Round trip").click()
  await button(page, "Run round trip").click()
  await expect(page.getByText("Aligned nodes", { exact: false })).toContainText("6 / 6", native)
  const q = JSON.parse(await save(page, /Returned Questionnaire/))
  expect(q.resourceType).toBe("Questionnaire")
})
