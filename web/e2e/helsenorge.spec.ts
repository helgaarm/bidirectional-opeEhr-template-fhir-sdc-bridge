import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import { expect, test, type Page } from "@playwright/test"
import { checkDisplay, checkNotice, notice } from "./notice"

const ready = { timeout: 30_000 }
const fixture = (name: string) => fileURLToPath(new URL("../../examples/helsenorge/" + name + ".json", import.meta.url))
const raw = (name: string) => readFile(fixture(name), "utf8")
const hash = (text: string) => createHash("sha256").update(text).digest("hex")
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true })
const content = (text: string) => ({ name: "synthetic.json", mimeType: "application/json", buffer: Buffer.from(text) })

async function saved(page: Page, name: string) {
  const pending = page.waitForEvent("download")
  await button(page, name).click()
  return readFile(await (await pending).path(), "utf8")
}

test.beforeEach(async ({ page }) => {
  await page.goto("/")
  await expect(button(page, "Form preview")).toBeEnabled(ready)
  await button(page, "Helsenorge").click()
  await expect(button(page, "Download draft")).toBeEnabled(ready)
})

test("project exact language drafts, preserve evidence and remove exports in strict mode", async ({ page }) => {
  for (const [key, name] of [["en", "English"], ["nb", "Bokmål"], ["nn", "Nynorsk"]] as const) {
    const pending = page.waitForResponse("**/api/v1/run")
    await button(page, name).click()
    const draft = await saved(page, "Download draft")
    expect(draft).toEqual(await raw(key + "/questionnaire"))
    const result = await saved(page, "Result JSON")
    expect(result).toEqual((await (await pending).json()).result)
    const report = JSON.parse(result)
    await checkNotice(page, report, key)
    expect(report).toMatchObject({
      status: "review", action: "project", release: "4.0.1", sourceSha256: hash(await raw("follow-up")),
      mappingSha256: hash(await raw("translations")), targetSha256: hash(draft),
      productionReady: false, profileAsserted: false, manifest: { language: key, approval: "unreviewed" },
    })
  }
  await button(page, "Findings").click()
  await expect(page.getByText("BILINGUAL_REVIEW_REQUIRED", { exact: true })).toBeVisible()
  await button(page, "Files").click()
  await page.getByText("Translation manifest", { exact: true }).click()
  expect(await saved(page, "Download translation manifest")).toBe(await raw("translations"))
  await page.getByLabel("Projection mode").selectOption("strict")
  await expect(button(page, "Download draft")).toHaveCount(0)
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
  await expect(button(page, "Preview")).toHaveCount(0)
  const blocked = JSON.parse(await saved(page, "Result JSON"))
  await checkNotice(page, blocked, "nn")
  expect(blocked.status).toBe("blocked")
  expect(blocked).not.toHaveProperty("questionnaire")

  await page.getByLabel("Form source").selectOption("upload")
  await page.getByLabel("openEHR Web Template file").setInputFiles(fixture("follow-up"))
  await page.getByLabel("Translation manifest", { exact: true }).setInputFiles(fixture("translations"))
  await page.getByLabel("Language tag").fill("en")
  await button(page, "Create draft").click()
  expect(await saved(page, "Download draft")).toEqual(await raw("en/questionnaire"))
})

test.describe("notice language", () => {
  test.use({ locale: "nn-NO" })

  test("only the explicit project language selects a message, including blocked uploads", async ({ page }) => {
    await checkDisplay(page, "nb")
    await button(page, "Workbench").click()
    await checkDisplay(page, "en")
    await button(page, "Helsenorge").click()
    await page.getByLabel("Form source").selectOption("upload")
    await page.getByLabel("Projection mode").selectOption("strict")
    await page.getByLabel("openEHR Web Template file").setInputFiles(fixture("follow-up"))
    await page.getByLabel("Translation manifest", { exact: true }).setInputFiles(fixture("translations"))
    for (const [tag, lang] of [["NB-no", "nb"], ["nN-NO", "nn"], ["de", "en"]] as const) {
      await page.getByLabel("Language tag").fill(tag)
      await expect(notice(page)).toHaveCount(0)
      await button(page, "Create draft").click()
      await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
      const report = JSON.parse(await saved(page, "Result JSON"))
      expect(report.requestedLanguage).toBe(tag)
      await checkNotice(page, report, lang)
    }
    // The source reader may fail before it can produce a nested projection.
    await page.getByLabel("openEHR Web Template file").setInputFiles(content("{"))
    await page.getByLabel("Language tag").fill("nn")
    await button(page, "Create draft").click()
    await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
    const early = JSON.parse(await saved(page, "Result JSON"))
    expect(early).not.toHaveProperty("projection")
    await checkNotice(page, early, "nn")
  })
})

test("withhold results for an altered inner warning, missing projection or misplaced notice", async ({ page }) => {
  const api = "**/api/v1/run"
  const { operationOutcome } = JSON.parse(await saved(page, "Result JSON"))
  await page.route(api, async route => {
    const response = await route.fetch()
    const reply = await response.json()
    const data = JSON.parse(reply.result)
    if (data.action === "authoring") data.operationOutcome = operationOutcome
    else if (data.requestedLanguage === "en") {
      delete data.projection
      delete data.openEhrManifest
    } else data.projection.operationOutcome.issue[0].details.text = "Untrusted notice"
    await route.fulfill({ response, json: { ...reply, result: JSON.stringify(data) } })
  })
  for (const action of ["Nynorsk", "English", "Authoring"]) {
    const pending = page.waitForResponse(api)
    await button(page, action).click()
    await pending
    await expect(page.getByRole("alert")).toContainText("INVALID_REPLY", ready)
    await expect(notice(page)).toHaveCount(0)
    await expect(button(page, "Result JSON")).toHaveCount(0)
    await expect(button(page, "Download draft")).toHaveCount(0)
    await expect(page.locator("body")).not.toContainText("Untrusted notice")
  }
})

test("check the exact preview, invalidate edits and flag a different variant on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const radios = page.getByRole("radiogroup", { name: "Ønsker du at vi kontakter deg?" })
  await expect(radios.getByLabel("Ikke besvart")).toBeChecked()
  await radios.getByLabel("Nei").check()
  const draft = await saved(page, "Download response")
  expect(draft).toContain('"valueBoolean": false')
  await button(page, "Response").click()
  await button(page, "Check response").click()
  const result = JSON.parse(await saved(page, "Response result"))
  expect(result).toMatchObject({ status: "review", action: "response", responseSha256: hash(draft),
    sourceSha256: hash(await raw("nb/questionnaire")) })
  await expect(page.getByText("QR_LANGUAGE_UNAVAILABLE", { exact: true })).toBeVisible()
  await expect(page.getByText("QR_SUBJECT_UNAVAILABLE", { exact: true })).toBeVisible()
  await expect(page.getByText("QR_BOOLEAN_INTENT_UNVERIFIED", { exact: true })).toBeVisible()
  await expect(page.getByText(/Refero could set false automatically/)).toBeVisible()
  await button(page, "Preview").click()
  await page.getByLabel("Andre kommentarer").fill("Synthetic comment")
  await radios.getByLabel("Ikke besvart").check()
  await button(page, "Response").click()
  await expect(button(page, "Response result")).toHaveCount(0)
  await button(page, "Check response").click()
  await expect(page.getByText("QR_BOOLEAN_UNANSWERED", { exact: true })).toBeVisible(ready)
  await expect(page.getByText("QR_BOOLEAN_INTENT_UNVERIFIED", { exact: true })).toHaveCount(0)
  await page.getByLabel("Response source").selectOption("untouched")
  await expect(button(page, "Response result")).toHaveCount(0)
  await expect(page.getByText(/untouched Bokmål form produced false automatically/)).toBeVisible()
  await button(page, "Check response").click()
  await expect(page.getByText("QR_QUESTIONNAIRE", { exact: true })).toBeVisible(ready)
  await expect(page.getByText("QR_BOOLEAN_INTENT_UNVERIFIED", { exact: true })).toBeVisible()
  expect(JSON.parse(await saved(page, "Response result"))).toMatchObject({
    status: "blocked", responseSha256: hash(await raw("authoring/fresh-response")),
  })
  await page.getByLabel("Response source").selectOption("nn")
  await button(page, "Check response").click()
  await expect(page.getByText("QR_LANGUAGE", { exact: true })).toBeVisible(ready)
  await expect(page.getByText("QR_QUESTIONNAIRE", { exact: true })).toBeVisible()
  expect(JSON.parse(await saved(page, "Response result")).status).toBe("blocked")
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await button(page, "Nynorsk").click()
  await expect(page.getByLabel("Andre kommentarar")).toHaveValue("", ready)
  await expect(page.getByLabel("Ikkje svart")).toBeChecked()
  await expect(button(page, "Download response")).toBeDisabled()
  await button(page, "Response").click()
  await expect(button(page, "Response result")).toHaveCount(0)
  await expect(button(page, "Check response")).toBeDisabled()
})

test("inspect an R4 file with a supplied response, then localize a byte-bound source", async ({ page }) => {
  await button(page, "Questionnaire").click()
  await page.getByLabel("Form source").selectOption("upload")
  const input = page.getByLabel("R4 Questionnaire file")
  await input.setInputFiles(fixture("en/questionnaire"))
  await button(page, "Inspect form").click()
  await expect(button(page, "Response")).toBeVisible(ready)
  await expect(notice(page)).toHaveCount(0)
  await expect(button(page, "Download draft")).toHaveCount(0)
  await button(page, "Response").click()
  await page.getByLabel("Response source").selectOption("upload")
  await page.getByLabel("Response file").setInputFiles(fixture("en/response"))
  await button(page, "Check response").click()
  expect(JSON.parse(await saved(page, "Response result"))).toMatchObject({
    status: "review", responseSha256: hash(await raw("en/response")), sourceSha256: hash(await raw("en/questionnaire")),
  })

  await input.setInputFiles(fixture("source"))
  await expect(button(page, "Response result")).toHaveCount(0)
  await page.getByLabel("Apply translation manifest").check()
  await page.getByLabel("Translation manifest", { exact: true }).setInputFiles(fixture("translations"))
  await page.getByLabel("Language tag").fill("nn")
  await button(page, "Create draft").click()
  expect(await saved(page, "Download draft")).toEqual(await raw("nn/questionnaire"))
  await expect(notice(page)).toHaveCount(0)
  await input.setInputFiles(content(await raw("source") + "\n"))
  await expect(button(page, "Download draft")).toHaveCount(0)
  await button(page, "Create draft").click()
  await expect(page.getByText("TRANSLATION_SOURCE_MISMATCH", { exact: true })).toBeVisible(ready)
  await expect(button(page, "Download draft")).toHaveCount(0)
  await page.getByLabel("Apply translation manifest").uncheck()
  const malformed = '{"broken":]}}'
  await input.setInputFiles(content(malformed))
  await button(page, "Inspect form").click()
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
  await button(page, "Files").click()
  await page.getByText("Source Questionnaire", { exact: true }).click()
  expect(await saved(page, "Download source Questionnaire")).toEqual(malformed)
})

test("use the workbench’s R4 source only and reset the panel on model change", async ({ page }) => {
  await button(page, "Model library").click()
  await button(page, "Open Medicines you take").click()
  await button(page, "Helsenorge").click(ready)
  await expect(button(page, "Download draft")).toBeEnabled(ready)
  await button(page, "Questionnaire").click()
  await expect(page.getByLabel("Form source")).toHaveValue("current")
  await button(page, "Inspect form").click()
  const original = await readFile(new URL("../../examples/reverse/inputs/medication-intake.json", import.meta.url), "utf8")
  expect(JSON.parse(await saved(page, "Result JSON"))).toMatchObject({
    action: "inspect", release: "4.0.1", sourceSha256: hash(original),
  })
  await button(page, "Model library").click()
  await button(page, "Open Intake · R5").click()
  await button(page, "Helsenorge").click(ready)
  await expect(button(page, "Download draft")).toBeEnabled(ready)
  await button(page, "Questionnaire").click()
  await expect(page.getByLabel("Form source")).toHaveValue("upload")
  await expect(page.getByRole("option", { name: "No R4 Questionnaire in workbench" })).toBeDisabled()
  await expect(button(page, "Result JSON")).toHaveCount(0)
  await expect(button(page, "Inspect form")).toBeDisabled()
})

test("compare synthetic Structor exports with both exact files and all affected locations", async ({ page }) => {
  await button(page, "Authoring").click()
  const pair = page.getByLabel("Files to compare")
  const finding = (code: string) => page.getByRole("listitem").filter({ hasText: code })
  await expect(finding("AUTHORING_VARIANT_MISSING")).toContainText("source /entry/1/resource/language", ready)
  await expect(finding("AUTHORING_VARIANT_MISSING")).toContainText("source /entry/2/resource/language")
  await expect(finding("AUTHORING_SECURITY_CHANGED")).toContainText("reExport /meta/security")
  await expect(finding("AUTHORING_EXPERIMENTAL_CHANGED")).toBeVisible()
  for (const name of ["Preview", "Response", "Download draft", "Inspect task"]) {
    await expect(button(page, name)).toHaveCount(0)
  }
  for (const [key, code] of [
    ["short", "AUTHORING_VARIANT_MISSING"], ["regional", "AUTHORING_NAME_CHANGED"],
    ["versions", "AUTHORING_MIXED_VERSIONS"], ["collision", "AUTHORING_CODE_COLLISION"],
    ["distinct", "AUTHORING_INITIAL_SELECTED_CHANGED"],
  ]) {
    await pair.selectOption(key)
    const original = await raw("authoring/" + key + "-input")
    const edited = await raw("authoring/" + key + "-output")
    await expect(page.getByText(hash(original), { exact: true })).toBeVisible(ready)
    await expect(page.getByText(hash(edited), { exact: true })).toBeVisible()
    await expect(finding(code)).toBeVisible()
    const report = JSON.parse(await saved(page, "Result JSON"))
    expect(report).toMatchObject({ action: "authoring", release: "4.0.1", status: "blocked",
      sourceSha256: hash(original), reExportSha256: hash(edited), productionReady: false, profileAsserted: false })
    expect(report).not.toHaveProperty("questionnaire")
    expect(report).not.toHaveProperty("targetSha256")
    if (key === "collision") {
      await expect(finding("AUTHORING_DISPLAY_CHANGED")).toBeVisible()
      await expect(finding("AUTHORING_INITIAL_SELECTED_CHANGED")).toBeVisible()
    } else if (key === "distinct") {
      await expect(finding("AUTHORING_DISPLAY_CHANGED")).toHaveCount(0)
      await expect(finding("AUTHORING_CODE_COLLISION")).toHaveCount(0)
    }
  }
})

test("keep authoring uploads independent, invalidate either change and retain blocked files locally", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const outside: string[] = []
  page.on("request", request => {
    if (new URL(request.url()).hostname !== "127.0.0.1") outside.push(request.url())
  })
  await button(page, "Authoring").click()
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const source = page.getByLabel("Original file", { exact: true })
  const reExport = page.getByLabel("Re-exported file", { exact: true })
  const compare = button(page, "Compare files")
  await page.getByLabel("Files to compare").selectOption("upload")
  await expect(button(page, "Result JSON")).toHaveCount(0)
  const original = await raw("nb/questionnaire")
  await reExport.setInputFiles(content(original + "\r\n"))
  await expect(compare).toBeDisabled()
  await source.setInputFiles(content(original))
  await compare.click()
  await expect(page.getByText("Review required", { exact: true })).toBeVisible(ready)
  await expect(page.getByText("AUTHORING_MODULE_PROVENANCE_REVIEW", { exact: true })).toBeVisible()
  await expect(button(page, "Download draft")).toHaveCount(0)
  expect(JSON.parse(await saved(page, "Result JSON"))).toMatchObject({
    status: "review", sourceSha256: hash(original), reExportSha256: hash(original + "\r\n"),
  })
  const malformed = '{"NO-ECHO":"<img src=https://example.invalid/never-fetch>",}'
  await reExport.setInputFiles(content(malformed))
  await expect(button(page, "Result JSON")).toHaveCount(0)
  await compare.click()
  await expect(page.getByText("Blocked", { exact: true })).toBeVisible(ready)
  expect(await saved(page, "Result JSON")).not.toContain("NO-ECHO")
  await button(page, "Files").click()
  for (const [label, text] of [["Original file", original], ["Re-exported file", malformed]]) {
    await page.locator("summary").filter({ hasText: label }).click()
    expect(await saved(page, "Download " + label.toLowerCase())).toBe(text)
  }
  await source.setInputFiles(content("ø".repeat(128 * 1024 + 1)))
  await expect(button(page, "Result JSON")).toHaveCount(0)
  await expect(button(page, "Download re-exported file")).toHaveCount(0)
  await compare.click()
  await expect(page.getByRole("alert")).toContainText("256 KiB")
  await source.setInputFiles(content(original))
  await reExport.setInputFiles(content(" ".repeat(256 * 1024 + 1)))
  await compare.click()
  await expect(page.getByRole("alert")).toContainText("256 KiB")
  await reExport.setInputFiles([])
  await expect(compare).toBeDisabled()
  await expect(page.getByRole("alert")).toHaveCount(0)
  expect(outside).toEqual([])
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test("refuse an authoring report linked to different re-export bytes", async ({ page }) => {
  await page.route("**/api/v1/run", async route => {
    const response = await route.fetch()
    const reply = await response.json()
    const report = JSON.parse(reply.result)
    report.reExportSha256 = report.sourceSha256
    await route.fulfill({ response, json: { ...reply, result: JSON.stringify(report) } })
  })
  await button(page, "Authoring").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY", ready)
  await expect(button(page, "Result JSON")).toHaveCount(0)
  await expect(button(page, "Files")).toHaveCount(0)
})

test("withhold a stale translation or a report for different answers", async ({ page }) => {
  const api = "**/api/v1/run"
  const original = JSON.parse(await saved(page, "Result JSON"))
  original.requestedLanguage = "nn"
  await page.route(api, async route => route.fulfill({ json: {
    result: JSON.stringify(original), target: await raw("nb/questionnaire"), explanation: "",
  } }), { times: 1 })
  await button(page, "Nynorsk").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY", ready)
  await expect(button(page, "Download draft")).toHaveCount(0)
  await expect(button(page, "Preview")).toHaveCount(0)
  await button(page, "English").click()
  await button(page, "Response").click(ready)
  await page.getByLabel("Response source").selectOption("en")
  await page.route(api, async route => {
    const response = await route.fetch()
    const reply = await response.json()
    const report = JSON.parse(reply.result)
    report.responseSha256 = hash(await raw("nn/response"))
    await route.fulfill({ response, json: { ...reply, result: JSON.stringify(report) } })
  }, { times: 1 })
  await button(page, "Check response").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY", ready)
  await expect(button(page, "Response result")).toHaveCount(0)
})

test("show the referenced attached variant and withhold a Bundle with a remote link", async ({ page }) => {
  await button(page, "Task / Bundle").click()
  const focus = page.getByRole("listitem").filter({ hasText: "Task focus" })
  await expect(focus).toContainText("/entry/2/resource", ready)
  await expect(focus).toContainText("nn")
  await expect(page.getByText("TASK_VARIANTS_UNVERIFIED", { exact: true })).toBeVisible()
  await expect(button(page, "Download draft")).toHaveCount(0)
  const outside: string[] = []
  page.on("request", request => {
    if (new URL(request.url()).hostname !== "127.0.0.1") outside.push(request.url())
  })
  await page.getByLabel("Form source").selectOption("upload")
  await expect(button(page, "Result JSON")).toHaveCount(0)
  const task = page.getByLabel("Task or Bundle file")
  await task.setInputFiles(fixture("tasks/blankett-nummer"))
  await button(page, "Inspect task").click()
  await expect(page.getByText("TASK_CATALOGUE_UNRESOLVED", { exact: true })).toBeVisible(ready)
  const bundle = JSON.parse(await raw("tasks/attached"))
  bundle.link = [{ relation: "next", url: "https://example.org/never-fetch" }]
  await task.setInputFiles(content(JSON.stringify(bundle)))
  await button(page, "Inspect task").click()
  await expect(page.getByText("TASK_BUNDLE_LINK_UNSUPPORTED", { exact: true })).toBeVisible(ready)
  expect(JSON.parse(await saved(page, "Result JSON")).status).toBe("blocked")
  await task.setInputFiles(content(" ".repeat(1024 * 1024 + 1)))
  await expect(button(page, "Result JSON")).toHaveCount(0)
  await button(page, "Inspect task").click()
  await expect(page.getByRole("alert")).toContainText("1 MiB")
  expect(outside).toEqual([])
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})
