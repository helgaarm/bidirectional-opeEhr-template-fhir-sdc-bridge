import { createHash } from "node:crypto"
import { readFileSync } from "node:fs"
import { readFile } from "node:fs/promises"
import { expect, test, type Page } from "@playwright/test"
import type { MappingRequest, MappingResult, MappingSetRevision, MappingTargetPackage,
  MappingWorkspacePackage } from "../../contracts/typescript/contracts"
import { checkNotice } from "./notice"

const api = "**/api/v1/run"
const ready = { timeout: 30_000 }
const button = (page: Page, name: string) => page.getByRole("button", { name, exact: true })
const active = (page: Page) => page.getByLabel("Active route")
const raw = (path: string) => readFileSync(new URL("../../" + path, import.meta.url), "utf8")
const file = (text: string) => ({ name: "synthetic.json", mimeType: "application/json", buffer: Buffer.from(text) })
const hash = (text: string) => createHash("sha256").update(text).digest("hex")
const measurements = raw("examples/workbench-mapping/measurements-package.json")
const composition = raw("examples/data/measurements/composition.json")
const response = raw("examples/data/measurements/response.json")
const context = raw("examples/data/measurements/context.json")

function revision(text: string): MappingSetRevision {
  const pkg: MappingWorkspacePackage = JSON.parse(text)
  expect(pkg.kind).toBe("workbench-mapping-package")
  const doc = pkg.documents.find(entry => entry.id === pkg.revisionRef.id)!
  expect(hash(doc.content)).toBe(pkg.revisionRef.sha256)
  return JSON.parse(doc.content)
}

async function open(page: Page, preset = "Measurement notes") {
  await button(page, "Mapping set").click()
  await button(page, preset).click()
  await expect(page.getByRole("dialog")).toHaveCount(0, ready)
}

async function download(page: Page, name: RegExp) {
  const pending = page.waitForEvent("download")
  await page.getByRole("button", { name }).click()
  return readFile(await (await pending).path(), "utf8")
}

async function save(page: Page) {
  await button(page, "Export").click()
  const text = await download(page, /^Mapping package/)
  await button(page, "Close").click()
  return text
}

async function reopen(page: Page, text: string) {
  await button(page, "Mapping set").click()
  await page.getByLabel("Mapping package").setInputFiles(file(text))
  await expect(page.getByRole("dialog")).toHaveCount(0)
}

async function noTarget(page: Page) {
  await button(page, "Export").click()
  await expect(page.getByRole("button", { name: /^(Trial output|Output )/ })).toHaveCount(0)
  await button(page, "Close").click()
}

async function perform(page: Page, action: string, op: MappingResult["operation"]) {
  const pending = page.waitForResponse(r => r.url().endsWith("/api/v1/run") && r.request().postDataJSON().op === op)
  await button(page, action).click()
  const reply = await pending
  expect(reply.ok()).toBe(true)
  const command = reply.request().postDataJSON()
  expect(Object.keys(command).sort()).toEqual(["op", "source"])
  const { result, target }: { result: string; target: string } = await reply.json()
  const sent: MappingRequest = JSON.parse(command.source)
  const receipt: MappingResult = JSON.parse(result)
  expect(receipt.operation).toBe(op)
  return { sent, result, target, receipt }
}

async function checkPlan(page: Page) {
  const plan = await perform(page, "Check plan", "mapping-plan")
  expect(plan.target).toBe("")
  await expect(page.getByText("Plan ready", { exact: true })).toBeVisible(ready)
  return plan
}

async function prepareTrial(page: Page, preset?: string) {
  await open(page, preset)
  await button(page, "Report").click()
  await checkPlan(page)
  await button(page, "Load test inputs").click()
}

test.beforeEach(async ({ page }) => {
  await page.goto("/")
  await expect(button(page, "Mapping set")).toBeEnabled(ready)
})

test("a library template and an independent R4 form reach review and Report without projection", async ({ page }) => {
  const template = raw("examples/poc/template.json")
  const questionnaire = raw("mappings/openehr/reuse-demo-questionnaire.json")
  const operations: string[] = []
  page.on("request", r => {
    if (r.url().endsWith("/api/v1/run")) operations.push(r.postDataJSON().op)
  })
  await open(page, "Start empty")
  await page.getByLabel("Library model").selectOption("equipment")
  await button(page, "Add from library").click()
  await button(page, "Add model").click()
  await page.getByLabel("Model file").setInputFiles(file(questionnaire))
  await expect(button(page, "Add to mapping")).toBeDisabled()
  await page.getByLabel("Source FHIR release").selectOption("4.0.1")
  await button(page, "Add to mapping").click()
  await expect(page.getByRole("dialog")).toHaveCount(0)
  await page.getByLabel("Registration").selectOption("both")
  await button(page, "Register routes").press("Enter")
  await expect(active(page).locator("option")).toHaveCount(2)
  await button(page, "openEHR Equipment checked").press("Enter")
  await button(page, "FHIR Has the equipment been checked?").press("Enter")
  await page.getByLabel("Binding rationale").fill("Synthetic proposal for independent review")
  await button(page, "Save binding").click()
  const draft = await save(page)
  expect(JSON.parse(draft).documents).toEqual(expect.arrayContaining([
    expect.objectContaining({ content: template, sha256: hash(template) }),
    expect.objectContaining({ content: questionnaire, sha256: hash(questionnaire) }),
  ]))
  const [forward, reverse] = revision(draft).routes
  expect(forward).toMatchObject({ direction: "forward", bindings: [{ disposition: "proposed",
    targetEndpoints: [{ modelAlias: "q", linkId: "inspected" }], rationale: "Synthetic proposal for independent review" }] })
  expect(reverse).toMatchObject({ direction: "reverse", bindings: [],
    sourceAliases: forward.targetAliases, targetAliases: forward.sourceAliases })
  expect(forward.id).not.toBe(reverse.id)
  await button(page, "Review connections").click()
  await expect(page.getByText(new RegExp("Mapping set .*" + JSON.parse(draft).revisionRef.sha256.slice(0, 12)))).toBeVisible()
  await expect(page.getByLabel("Use current Questionnaire")).toBeChecked()
  await expect(page.getByLabel("Include current Web Template")).toBeChecked()
  await page.getByLabel("Semantic catalogue").setInputFiles(file(raw("examples/semantic/catalog.json")))
  const pending = page.waitForRequest(r => r.url().endsWith("/api/v1/run") && r.postDataJSON().op === "discover")
  await button(page, "Discover candidates").click()
  expect((await pending).postDataJSON()).toMatchObject({ source: questionnaire, templates: [template] })
  await expect(button(page, "Discovery JSON")).toBeVisible()
  await button(page, "Workbench").click()
  await button(page, "Report").click()
  await expect(active(page)).toHaveValue(forward.id)
  expect(await save(page)).toBe(draft)
  expect(operations).not.toContain("convert")
  const blocked = await perform(page, "Check plan", "mapping-plan")
  expect(blocked.receipt.report.blockers).toContain("MAPPING_IMPLEMENTATION_UNAVAILABLE")
  expect(blocked.receipt.plan).toBeUndefined()
  await expect(page.getByText("Plan blocked", { exact: true })).toBeVisible()
  await expect(button(page, "Run trial")).toBeDisabled()
  await noTarget(page)
  await reopen(page, draft)
  expect(await save(page)).toBe(draft)
})

test("using a generated pair preserves both original files and waits for explicit registration", async ({ page }) => {
  await button(page, "Export").click()
  const template = await download(page, /^Source Web Template/)
  const questionnaire = await download(page, /^FHIR Questionnaire/)
  await button(page, "Close").click()
  const operations: string[] = []
  page.on("request", r => {
    if (r.url().endsWith("/api/v1/run")) operations.push(r.postDataJSON().op)
  })
  await open(page, "Use generated pair")
  const text = await save(page)
  const pkg: MappingWorkspacePackage = JSON.parse(text)
  expect(pkg.editingState).toBe("draft")
  expect(revision(text)).toMatchObject({ routes: [], requestedDirections: [], models: [
    { derivation: "imported-definition", documentRef: { sha256: hash(template) } },
    { derivation: "generated-definition", documentRef: { sha256: hash(questionnaire) } },
  ] })
  expect(pkg.documents.map(d => d.content)).toEqual(expect.arrayContaining([template, questionnaire]))
  expect(operations).not.toContain("convert")
})

test("report-only inspection cannot supply values or defaults to a generated local Questionnaire", async ({ page }) => {
  await open(page, "Use current model")
  const before = await save(page)
  await page.getByText("Only have a report?").press("Enter")
  await page.getByLabel("Inspect report").setInputFiles(file(composition))
  await expect(page.getByText(/instance-observed .*occurrences/)).toBeVisible()
  await expect(page.getByRole("main")).not.toContainText(/Indoor measurement|Synthetic recorder/)
  expect(await save(page)).toBe(before)
  await page.getByLabel("Inspect report").setInputFiles(file(response))
  await expect(page.getByRole("alert")).toContainText("INSTANCE_READER_UNAVAILABLE")
  await button(page, "Generate Questionnaire").click()
  await expect(page.getByText(/Local draft generated/)).toBeVisible(ready)
  const generated = await save(page)
  const [template, form] = revision(generated).models
  expect(template.documentRef.sha256).toBe(hash(raw("web/examples/vital-signs.json")))
  expect(form).toMatchObject({ derivation: "generated-definition", formatVersion: "4.0.1" })
  expect(form.canonical).toBeUndefined()
  expect(generated).not.toMatch(/Indoor measurement|Synthetic recorder|Patient\/synthetic-1/)
  await button(page, "Export").click()
  const q = JSON.parse(await download(page, /^q · questionnaire/))
  expect(q).toMatchObject({ resourceType: "Questionnaire", status: "draft" })
  expect(q.url).toBeUndefined()
  expect(q.meta?.profile).toBeUndefined()
})

test("removing reverse creates a forward-only revision even for a two-way adapter", async ({ page }) => {
  await open(page)
  await button(page, "New revision").click()
  await active(page).selectOption("reverse")
  await button(page, "Remove route").click()
  await button(page, "Freeze revision").click()
  await expect(active(page).locator("option")).toHaveCount(1)
  const text = await save(page)
  expect(JSON.parse(text).editingState).toBe("frozen")
  const next = revision(text)
  expect(next.previousRevisionLock?.sha256).toBe(JSON.parse(measurements).revisionRef.sha256)
  expect(next.requestedDirections).toEqual(["forward"])
  expect(next.routes).toMatchObject([{ direction: "forward" }])
  expect(next.routes[0].pairedRouteId).toBeUndefined()
  await button(page, "Report").click()
  const { sent, receipt } = await checkPlan(page)
  expect(sent).toMatchObject({ workspace: text, direction: "forward", mode: "synthetic-only" })
  expect(JSON.parse(receipt.plan!).assessment.executionStatus).toBe("ready")
  const denied = await page.request.post("/api/v1/run", {
    headers: { Origin: new URL(page.url()).origin, "X-Bridge-Request": "1" },
    data: { op: "mapping-plan", source: JSON.stringify({ ...sent, direction: "reverse", routeId: "reverse" }) },
  })
  const blocked = await denied.json()
  expect(blocked.target).toBe("")
  expect(JSON.parse(blocked.result).report.blockers).toContain("DIRECTION_NOT_REGISTERED")
})

test("explicit context produces the exact response and reopening keeps only the registration", async ({ page }) => {
  await open(page)
  await button(page, "Form preview").click()
  const note = page.getByLabel("Notes on the reading", { exact: true })
  await note.fill("Synthetic unsaved answer")
  await button(page, "Report").click()
  const plan = await checkPlan(page)
  expect(JSON.parse(plan.receipt.plan!)).toMatchObject({ direction: "forward",
    assessment: { requiredContextKeys: expect.arrayContaining(["authored", "startTime", "composerName"]) } })
  await page.getByLabel("Synthetic input").setInputFiles(file(composition))
  await expect(button(page, "Run trial")).toBeDisabled()
  await page.getByLabel("Execution context").setInputFiles(file(context))
  const trial = await perform(page, "Run trial", "mapping-run")
  expect(trial.sent).toMatchObject({ input: composition, context, plan: plan.receipt.plan })
  expect(trial.target).toBe(raw("examples/data/measurements/returned.json"))
  expect(trial.receipt).toMatchObject({ targetKind: "native", targetSha256: hash(trial.target),
    report: { status: "review", clinicalApproval: false } })
  await expect(page.getByText("Trial completed", { exact: true })).toBeVisible()
  await checkNotice(page, trial.receipt.report)
  await button(page, "Export").click()
  expect(await download(page, /^Trial output/)).toBe(trial.target)
  expect(await download(page, /^Trial receipt/)).toBe(trial.result)
  const text = await download(page, /^Mapping package/)
  expect(text).toBe(measurements)
  expect(text).not.toMatch(/Synthetic unsaved answer|Indoor measurement|Patient\/synthetic-1|Synthetic recorder/)
  await button(page, "Close").click()
  await button(page, "Source & target").click()
  await page.getByLabel("Compare with source").selectOption({ label: "Trial output · response" })
  expect(await download(page, /^Download Trial output/)).toBe(trial.target)
  await button(page, "Form preview").click()
  await expect(note).toHaveValue("Synthetic unsaved answer")
  await reopen(page, text)
  await expect(active(page).locator("option")).toHaveCount(2)
  await button(page, "Report").click()
  await expect(button(page, "Run trial")).toBeDisabled()
  await noTarget(page)
  await button(page, "Form preview").click()
  await expect(note).toHaveValue("")
  expect(await page.evaluate(() => [localStorage.length, sessionStorage.length])).toEqual([0, 0])
})

test("the Help demo chooser and a failed import preserve the current route and unsaved answers", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  async function chooseDemo() {
    await button(page, "Help").press("Enter")
    await button(page, "Start mapping demo").press("Enter")
    await expect(page.getByRole("dialog", { name: "Mapping set" })).toBeVisible()
  }
  await chooseDemo()
  await button(page, "Measurement notes").click()
  await expect(page.getByRole("dialog")).toHaveCount(0, ready)
  await active(page).selectOption("reverse")
  await button(page, "Form preview").click()
  const note = page.getByLabel("Notes on the reading", { exact: true })
  await note.fill("Unsaved synthetic comment")

  await chooseDemo()
  expect(await download(page, /^Save current set$/)).toBe(measurements)
  await page.keyboard.press("Escape")
  await expect(active(page)).toHaveValue("reverse")
  await expect(note).toHaveValue("Unsaved synthetic comment")

  await button(page, "Mapping set").click()
  const altered = JSON.parse(measurements)
  altered.documents[0].content += "\n"
  await page.getByLabel("Mapping package").setInputFiles(file(JSON.stringify(altered)))
  await expect(page.getByRole("alert")).toContainText("MODEL_REVISION_MISMATCH")
  await button(page, "Close").click()
  await expect(active(page)).toHaveValue("reverse")
  await expect(note).toHaveValue("Unsaved synthetic comment")
  expect(await save(page)).toBe(measurements)
})

test("instance return uses each first target, both contexts and two independently checked plans", async ({ page }) => {
  await open(page)
  await button(page, "Round trip").click()
  for (const direction of ["forward", "reverse"]) {
    const forward = direction === "forward"
    const back = forward ? "reverse" : "forward"
    const start = (forward ? composition : response).replace("Indoor measurement", "Synthetic edited reading")
    await active(page).selectOption(direction)
    await checkPlan(page)
    await page.getByLabel("Synthetic input").setInputFiles(file(start))
    await page.getByLabel("Execution context").setInputFiles(file(context))
    await expect(button(page, "Run instance round trip")).toBeDisabled()
    await page.getByLabel("Return context").setInputFiles(file(context))
    const { sent, target, receipt } = await perform(page, "Run instance round trip", "mapping-roundtrip")
    expect(sent).toMatchObject({ direction, input: start, context, returnContext: context })
    expect(JSON.parse(sent.plan!).direction).toBe(direction)
    expect(JSON.parse(sent.returnPlan!).direction).toBe(back)
    expect(receipt.comparison).toMatchObject({ status: "passed", scope: expect.any(String) })
    const [first, second] = receipt.receipts!
    expect(first).toMatchObject({ direction, planLock: { sha256: hash(sent.plan!) },
      inputLocks: [{ sha256: hash(start) }], contextLock: { sha256: hash(context) } })
    expect(second).toMatchObject({ direction: back, planLock: { sha256: hash(sent.returnPlan!) },
      inputLocks: [{ sha256: first.outputs[0].sha256 }], outputs: [{ sha256: hash(target) }] })
    expect(JSON.parse(target)).toEqual(JSON.parse(start))
    expect(target).toContain("171.20")
    await expect(page.getByText("Round trip passed", { exact: true })).toBeVisible()
    await checkNotice(page, receipt.report)
    await button(page, "Export").click()
    expect(await download(page, /^Trial output/)).toBe(target)
    await button(page, "Close").click()
  }
})

test("an incomplete context or an in-progress response withholds the composition but keeps the warning", async ({ page }) => {
  await open(page)
  await active(page).selectOption("reverse")
  await button(page, "Report").click()
  await checkPlan(page)
  const incomplete = JSON.parse(context)
  delete incomplete.composerName
  for (const [input, execution, reason] of [
    [response, JSON.stringify(incomplete), "CONTEXT_REQUIRED"],
    [response.replace("completed", "in-progress"), context, "QR_CONTEXT"],
  ]) {
    await page.getByLabel("Synthetic input").setInputFiles(file(input))
    await page.getByLabel("Execution context").setInputFiles(file(execution))
    const refused = await perform(page, "Run trial", "mapping-run")
    expect(refused.sent.input).toBe(input)
    expect(refused.target).toBe("")
    expect(refused.receipt.report.status).toBe("blocked")
    expect(refused.receipt.report.blockers).toContain(reason)
    expect(refused.result).not.toContain("Indoor measurement")
    await expect(page.getByText("Trial blocked", { exact: true })).toBeVisible()
    await checkNotice(page, refused.receipt.report)
    await button(page, "Export").click()
    await expect(page.getByRole("button", { name: /^Trial output/ })).toHaveCount(0)
    expect(await download(page, /^Trial receipt/)).toBe(refused.result)
    await button(page, "Close").click()
  }
})

test("a damaged nested warning with otherwise valid output revokes the previous download", async ({ page }) => {
  await prepareTrial(page)
  const { target, receipt } = await perform(page, "Run trial", "mapping-run")
  await expect(page.getByText("Trial completed", { exact: true })).toBeVisible()
  const run = receipt.receipts![0]
  const nested = JSON.parse(run.report)
  nested.report.operationOutcome.issue[0].details.text = "Untrusted warning"
  run.report = JSON.stringify(nested)
  await page.route(api, route => route.fulfill({ json: {
    result: JSON.stringify(receipt), target, explanation: "",
  } }), { times: 1 })
  await button(page, "Run trial").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY")
  await expect(page.getByRole("main")).not.toContainText("Untrusted warning")
  await noTarget(page)
})

test("switching routes invalidates results and ignores a late reply even after switching back", async ({ page }) => {
  await prepareTrial(page)
  await page.route(api, async route => {
    const reply = await route.fetch()
    expect((await reply.json()).target).toBe(raw("examples/data/measurements/returned.json"))
    await active(page).selectOption("reverse")
    await active(page).selectOption("forward")
    await route.fulfill({ response: reply })
  }, { times: 1 })
  await perform(page, "Run trial", "mapping-run")
  await expect(active(page)).toHaveValue("forward")
  await expect(button(page, "Run trial")).toBeDisabled()
  await noTarget(page)
  expect(await save(page)).toBe(measurements)
  await expect(page.getByRole("alert")).toHaveCount(0)
})

test("swapping identical outputs between events blocks the whole batch despite a fresh digest", async ({ page }) => {
  await prepareTrial(page, "Batch")
  await button(page, "Add event").click()
  for (const [index, name] of ["measurements", "medicines"].entries()) {
    const suffix = " input-" + (index + 3)
    const folder = "examples/data/" + name + "/"
    await page.getByLabel("Synthetic input" + suffix).setInputFiles(file(raw(folder + "composition.json")))
    await page.getByLabel("Execution context" + suffix).setInputFiles(file(raw(folder + "context.json")))
  }
  const { receipt, result, target } = await perform(page, "Run trial", "mapping-run")
  expect(receipt).toMatchObject({ targetKind: "mapping-package", targetSha256: hash(target) })
  const batch: MappingTargetPackage = JSON.parse(target)
  expect(batch.outputs).toHaveLength(4)
  const [first, second, repeated] = batch.outputs
  expect(new Set(batch.outputs.map(o => o.outputId)).size).toBe(4)
  expect(first.alias).not.toBe(second.alias)
  expect(repeated.content).toBe(first.content)
  expect(receipt.outputs![0].eventId).not.toBe(receipt.outputs![2].eventId)
  await expect(page.getByText("Trial completed", { exact: true })).toBeVisible()
  await button(page, "Export").click()
  expect(await download(page, /^Trial output package/)).toBe(target)
  const individual = page.getByRole("button", { name: /^Output / })
  await expect(individual).toHaveCount(4)
  for (const [i, output] of batch.outputs.entries()) {
    expect(hash(output.content)).toBe(output.sha256)
    await expect(individual.nth(i)).toContainText(output.outputId)
    const pending = page.waitForEvent("download")
    await individual.nth(i).click()
    expect(await readFile(await (await pending).path(), "utf8")).toBe(output.content)
  }
  await button(page, "Close").click()

  const swapped = first.outputId
  first.outputId = repeated.outputId
  repeated.outputId = swapped
  const altered = JSON.parse(result)
  const changed = JSON.stringify(batch)
  altered.targetSha256 = hash(changed)
  await page.route(api, route => route.fulfill({ json: {
    result: JSON.stringify(altered), target: changed, explanation: "",
  } }), { times: 1 })
  await button(page, "Run trial").click()
  await expect(page.getByRole("alert")).toContainText("INVALID_REPLY")
  await noTarget(page)
})
