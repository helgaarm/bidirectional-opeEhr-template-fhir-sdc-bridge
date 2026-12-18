import { createHash } from "node:crypto"
import { readFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"
import { expect, test, type Page } from "@playwright/test"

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
  for (const [key, name] of [["nb", "Bokmål"], ["nn", "Nynorsk"], ["en", "English"]]) {
    await button(page, name).click()
    const draft = await saved(page, "Download draft")
    expect(draft).toEqual(await raw(key + "/questionnaire"))
    const report = JSON.parse(await saved(page, "Result JSON"))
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
  expect(blocked.status).toBe("blocked")
  expect(blocked).not.toHaveProperty("questionnaire")

  await page.getByLabel("Form source").selectOption("upload")
  await page.getByLabel("openEHR Web Template file").setInputFiles(fixture("follow-up"))
  await page.getByLabel("Translation manifest", { exact: true }).setInputFiles(fixture("translations"))
  await page.getByLabel("Language tag").fill("en")
  await button(page, "Create draft").click()
  expect(await saved(page, "Download draft")).toEqual(await raw("en/questionnaire"))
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
  await button(page, "Preview").click()
  await page.getByLabel("Andre kommentarer").fill("Synthetic comment")
  await button(page, "Response").click()
  await expect(button(page, "Response result")).toHaveCount(0)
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
