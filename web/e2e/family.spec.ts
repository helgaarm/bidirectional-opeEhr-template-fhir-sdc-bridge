import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { expect, test, type Page } from "@playwright/test"
import { checkNotice, notice } from "./notice"

const ready = { timeout: 30_000 }
const api = "**/api/v1/run"
const policy = "family-interview/1.0.0"
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true })
const person = (page: Page, name: string) => page.getByRole("group", { name, exact: true })
const choice = (page: Page, who: string, name: string) => person(page, who).getByRole("radio", { name, exact: true })
const summary = (page: Page) => page.getByRole("complementary", { name: "Interview summary" })
const digest = (value: unknown) => createHash("sha256").update(JSON.stringify(value)).digest("hex")
const fixture = async (file: string) => JSON.parse(await readFile(new URL("../../" + file, import.meta.url), "utf8"))

async function blank(page: Page) {
  await expect(page.getByRole("heading", { level: 1, name: "Family history", exact: true })).toBeVisible()
  await expect(summary(page)).toBeVisible()
  await expect(notice(page)).toHaveCount(0)
  await expect(page.getByRole("radio", { checked: true })).toHaveCount(0)
  await expect(summary(page).locator("dd")).toHaveText(["Unanswered", "Unanswered", "Unanswered"])
  await expect(button(page, "Review answers")).toBeDisabled()
  await expect(button(page, "Download review")).toBeDisabled()
}

async function review(page: Page) {
  const pending = page.waitForResponse(api)
  await button(page, "Review answers").click()
  await expect(page.getByRole("status")).toContainText("Review ready", ready)
  await expect(button(page, "Download review")).toBeEnabled()
  return pending
}

test.beforeEach(async ({ page }) => {
  await page.goto("/")
  await expect(button(page, "Family history")).toBeEnabled(ready)
  await button(page, "Family history").click()
  await blank(page)
})

test("keyboard choices are exclusive and clearing No leaves an incomplete interview", async ({ page }) => {
  const requests: string[] = []
  page.on("request", request => {
    if (request.method() !== "GET" || request.resourceType() === "fetch") requests.push(request.url())
  })
  await expect(page.getByRole("radio")).toHaveCount(10)
  await expect(page.getByRole("checkbox")).toHaveCount(0)
  await expect(page.getByRole("main")).not.toContainText(/\[Bridge\]|bridge-absent|bridge-reason|at000[567]/,
    { useInnerText: true })
  for (const name of ["Patient", "Relative A", "Relative B"]) {
    await expect(person(page, name)).toHaveAccessibleDescription(/Prior symptom reported\?/)
    await expect(person(page, name).getByRole("radio")).toHaveCount(name === "Patient" ? 2 : 4)
    await expect(button(page, "Clear answer for " + name)).toBeDisabled()
  }
  await button(page, "Start over").focus()
  await page.keyboard.press("Tab")
  await expect(choice(page, "Patient", "Yes")).toBeFocused()
  await page.keyboard.press("Space")
  await expect(choice(page, "Patient", "Yes")).toBeChecked()
  await page.keyboard.press("ArrowRight")
  await expect(choice(page, "Patient", "No")).toBeFocused()
  await expect(choice(page, "Patient", "No")).toBeChecked()
  await choice(page, "Relative B", "Yes").check()
  await expect(button(page, "Review answers")).toBeDisabled()
  await choice(page, "Relative A", "Yes").press("Space")
  for (const answer of ["Yes", "No", "Answer withheld", "Details absent"]) {
    if (answer !== "Yes") await page.keyboard.press("ArrowDown")
    await expect(choice(page, "Relative A", answer)).toBeFocused()
    await expect(choice(page, "Relative A", answer)).toBeChecked()
    await expect(person(page, "Relative A").getByRole("radio", { checked: true })).toHaveCount(1)
    await expect(summary(page).locator("dd")).toHaveText(["No", answer, "Yes"])
  }
  await expect(button(page, "Review answers")).toBeEnabled()
  await button(page, "Clear answer for Patient").press("Enter")
  await expect(choice(page, "Patient", "Yes")).toBeFocused()
  await expect(person(page, "Patient").getByRole("radio", { checked: true })).toHaveCount(0)
  await expect(summary(page).locator("dd")).toHaveText(["Unanswered", "Details absent", "Yes"])
  await expect(button(page, "Review answers")).toBeDisabled()
  await choice(page, "Patient", "No").check()
  await button(page, "Clear answer for Relative A").click()
  await expect(person(page, "Relative A").getByRole("radio", { checked: true })).toHaveCount(0)
  await expect(summary(page).locator("dd")).toHaveText(["No", "Unanswered", "Yes"])
  await expect(button(page, "Review answers")).toBeDisabled()
  await expect(button(page, "Download review")).toBeDisabled()
  expect(requests).toEqual([])
})

test("narrow review keeps each dated relative with their answer in both downloaded records", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 850 })
  await button(page, "Load reviewed example").click()
  await expect(summary(page).locator("dd")).toHaveText(["No", "Answer withheld", "Details absent"])
  await button(page, "Remove Relative B").click()
  await expect(button(page, "Remove Relative A")).toBeDisabled()
  await expect(person(page, "Relative B")).toHaveCount(0)
  await button(page, "Add relative").click()
  await expect(choice(page, "Relative B", "Yes")).toBeFocused()
  await expect(person(page, "Relative B").getByRole("radio", { checked: true })).toHaveCount(0)
  await expect(button(page, "Review answers")).toBeDisabled()
  await choice(page, "Relative B", "Details absent").check()
  await button(page, "Add relative").click()
  await expect(button(page, "Add relative")).toBeDisabled()
  await expect(button(page, "Review answers")).toBeDisabled()
  await choice(page, "Relative C", "No").check()
  await button(page, "Move Relative A down").click()
  await button(page, "Move Relative C up").click()
  await button(page, "Move Relative C up").click()
  await expect(choice(page, "Relative C", "No")).toBeFocused()
  await expect(button(page, "Move Relative C up")).toBeDisabled()
  await expect(button(page, "Move Relative A down")).toBeDisabled()
  await expect(choice(page, "Relative C", "No")).toBeChecked()
  await expect(choice(page, "Relative B", "Details absent")).toBeChecked()
  await expect(choice(page, "Relative A", "Answer withheld")).toBeChecked()

  const response = await review(page)
  const request = { policy, personal: "no", relatives: [
    { id: "c", choice: "no" }, { id: "b", choice: "absent" }, { id: "a", choice: "withheld" },
  ] }
  const sent = response.request().postDataJSON()
  expect({ ...sent, source: JSON.parse(sent.source) }).toEqual({ op: "family", source: request })
  await expect(summary(page).locator("dt:visible")).toHaveText([
    "Patient", /Relative C.*2025-06-12/s, /Relative B.*2023-06-01/s, /Relative A.*2024-05-01/s,
  ])
  await expect(summary(page).locator("dd:visible")).toHaveText(["No", "No", "Details absent", "Answer withheld"])
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const pending = page.waitForEvent("download")
  await button(page, "Download review").click()
  const download = await pending
  expect(download.suggestedFilename()).toBe("family-history-review.json")
  const raw = await readFile(await download.path(), "utf8")
  expect(raw).toBe((await response.json()).result)
  const evidence = JSON.parse(raw)
  expect(evidence).toMatchObject({ policy, status: "review", clinicalApproval: false,
    report: { bidirectionalReplay: true, verifiedClinicalBindings: 0, externalValidation: "not-run-in-core" } })
  expect(evidence.request).toEqual(request)
  await checkNotice(page, evidence.report)
  expect(evidence.model).toEqual(await fixture("examples/clinical-models/family-history.json"))

  // The independent CBA case pins all identities, dates, parent links, markers and record metadata.
  const independent = await fixture("validation/authoring/family-review.json")
  const expected = independent.bothDirections.cba.sha256
  expect(digest(evidence.sample)).toBe(expected["sample.json"])
  expect(digest(evidence.execution)).toBe(expected["execution.json"])
  expect(digest(evidence.composition)).toBe(expected["composition.json"])
  expect(digest(evidence.questionnaire)).toBe(independent.inputs["family-history.json"])
  const { text, ...plain } = evidence.response
  expect(digest(plain)).toBe(expected["response.json"])
  expect(text).toEqual({ status: "additional", div:
    '<div xmlns="http://www.w3.org/1999/xhtml" lang="en" xml:lang="en">' +
    "<p>Synthetic family history. In progress for review only.</p>" +
    "<p>The patient answered interview questions about themselves and their relatives. " +
    "The history covers 2023-01-01 (inclusive) to 2026-03-01 (exclusive).</p>" +
    "<p>Patient. Prior symptom reported? No.</p>" +
    "<p>Relative entry 1. Historical event on 2025-06-12. Prior symptom reported? No.</p>" +
    "<p>Relative entry 2. Historical event on 2023-06-01. Prior symptom reported? Details absent.</p>" +
    "<p>Relative entry 3. Historical event on 2024-05-01. Prior symptom reported? Answer withheld.</p></div>" })
  await button(page, "Move Relative A up").click()
  await expect(notice(page)).toHaveCount(0)
  await expect(button(page, "Download review")).toBeDisabled()
  await expect(button(page, "Review answers")).toBeEnabled()
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test("editing revokes the download and a valid review of different answers is refused", async ({ page }) => {
  await button(page, "Load reviewed example").click()
  const original = await (await review(page)).json()
  await choice(page, "Relative A", "Yes").check()
  await expect(button(page, "Download review")).toBeDisabled()
  await page.route(api, route => route.fulfill({ json: original }), { times: 1 })
  await button(page, "Review answers").click()
  await expect(page.getByRole("alert")).toContainText("Could not verify the review")
  await expect(button(page, "Download review")).toBeDisabled()
  await expect(choice(page, "Relative A", "Yes")).toBeChecked()

  // Even with the same answers and fresh transport digests, attribution cannot change.
  await choice(page, "Relative A", "Answer withheld").check()
  const other = JSON.parse(original.result)
  other.response.subject = { reference: "Patient/synthetic-other" }
  other.report.responseSha256 = other.sdcContext.nativeSha256 = digest(other.response)
  other.report.sdcContextSha256 = digest(other.sdcContext)
  await page.route(api, route => route.fulfill({ json: { ...original, result: JSON.stringify(other) } }), { times: 1 })
  await button(page, "Review answers").click()
  await expect(page.getByRole("alert")).toContainText("Could not verify the review")
  await expect(button(page, "Download review")).toBeDisabled()
  await choice(page, "Relative A", "Yes").check()

  await choice(page, "Patient", "Yes").check()
  await expect(page.getByRole("alert")).toHaveCount(0)
  await page.route(api, route => route.fulfill({ status: 503, json: { error: "NO_ECHO" } }), { times: 1 })
  await button(page, "Review answers").click()
  await expect(page.getByRole("alert")).toContainText("Could not verify the review")
  await expect(page.getByRole("main")).not.toContainText("NO_ECHO")
  await expect(button(page, "Download review")).toBeDisabled()
  const retry = await review(page)
  const evidence = JSON.parse((await retry.json()).result)
  await expect(page.getByRole("alert")).toHaveCount(0)
  expect(evidence.response.item[0].item).toEqual([
    { linkId: "personal", answer: [{ valueBoolean: true }] },
    { linkId: "family", item: [{ linkId: "related", answer: [{ valueBoolean: true }] }] },
    { linkId: "family", item: [{ linkId: "bridge-absent", answer: [{ valueBoolean: true }] }] },
  ])
})

test("a late reply cannot re-enable export even after restoring the same choices", async ({ page }) => {
  await button(page, "Load reviewed example").click()
  await page.route(api, async route => {
    const response = await route.fetch()
    await expect(button(page, "Review answers")).toBeDisabled()
    await choice(page, "Patient", "Yes").check()
    await choice(page, "Patient", "No").check()
    await route.fulfill({ response })
  }, { times: 1 })
  const pending = page.waitForResponse(api)
  await button(page, "Review answers").click()
  const delayed = await pending
  expect(delayed.ok()).toBe(true)
  await delayed.finished()
  await expect(button(page, "Review answers")).toBeEnabled()
  await expect(button(page, "Download review")).toBeDisabled()
  await expect(page.getByRole("alert")).toHaveCount(0)
  await review(page)
  await button(page, "Start over").click()
  await blank(page)
})

test("leaving the interview or opening a new model discards all answers and exports", async ({ page }) => {
  await button(page, "Load reviewed example").click()
  await button(page, "Workbench").click()
  await button(page, "Family history").click()
  await blank(page)
  await button(page, "Load reviewed example").click()
  await review(page)
  await button(page, "Model library").click()
  await button(page, "Open Equipment check").click()
  await button(page, "Family history").click(ready)
  await blank(page)
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})
