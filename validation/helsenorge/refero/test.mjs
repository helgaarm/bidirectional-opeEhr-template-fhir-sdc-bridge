import { build } from "vite"
import { chromium } from "playwright-core"
import { readFile } from "node:fs/promises"
import { createHash } from "node:crypto"
import assert from "node:assert/strict"

const fixtures = {
  nb: ["b7baf6914192fb3b4a588f4cbd0d66d787f2275bc4e56c47dcbf6dbee2175213", "a459e1ca10f6e2639cc649502c3118e0e3e7d752d7dbb567023162e9c21727c8"],
  nn: ["f7f586ad31ecb6cefb3783df22e69b295d33911fd79d9852ebffe5c3d98d98ad", "24cc49af078e239e339bff0db8f6bc0dba7f8658e2e5cc0472e6c3bb651af9c0"],
  en: ["aa57fb048204925c93d2efe8fc0aab5581c7f464f62b9f345b7971847f1875cf", "998d6e7b931e484b662fd844ea5296cdef236fbcf65f14767277e697ef5e3b7b"]
}

async function readFixture(language, name, digest) {
  const bytes = await readFile(new URL(`../../../examples/helsenorge/${language}/${name}.json`, import.meta.url))
  assert.equal(createHash("sha256").update(bytes).digest("hex"), digest, "Unexpected fixture bytes")
  return JSON.parse(bytes)
}

// Keep the complete renderer, including its worker and stylesheet, in memory.
const [bundle] = await build({
  configFile: false,
  publicDir: false,
  envDir: false,
  css: {
    preprocessorOptions: {
      scss: { silenceDeprecations: ["import", "if-function", "global-builtin", "color-functions"] },
    },
  },
  define: { "process.env.NODE_ENV": '"production"' },
  build: {
    write: false,
    lib: { entry: "mount.jsx", formats: ["es"] },
    rolldownOptions: {
      output: { codeSplitting: false },
      onwarn(warning, log) {
        // Every component runs in Chromium. There are no React Server Components.
        if (warning.code !== "MODULE_LEVEL_DIRECTIVE") log(warning)
      },
    },
  },
})

async function openRenderer(browser) {
  const context = await browser.newContext({ offline: true, serviceWorkers: "block" })
  const page = await context.newPage()
  page.setDefaultTimeout(5000)
  const origin = "https://refero.invalid/"
  const files = new Map([
    [origin, ["text/html", `<!doctype html><meta charset="utf-8">
      <meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none';
        form-action 'none'; style-src 'self' 'unsafe-inline'; font-src data:; img-src data:;
        script-src 'self' data: blob:; worker-src blob: data:">
      <link rel="stylesheet" href="/style.css"><div id="test"></div>
      <script type="module" src="/mount.js"></script>`]],
    [origin + "mount.js", ["text/javascript", bundle.output.find(file => file.isEntry).code]],
    [origin + "style.css", ["text/css", bundle.output.find(file => file.fileName.endsWith(".css")).source]],
  ])
  let errors = 0
  page.on("pageerror", () => errors++)
  page.on("console", message => {
    if (message.type() === "error") errors++
  })
  await context.route("**/*", route => {
    const request = route.request()
    const file = files.get(request.url())
    if (!file || request.method() !== "GET") {
      errors++
      return route.abort()
    }
    files.delete(request.url())
    return route.fulfill({ contentType: file[0], body: file[1] })
  })
  await page.goto(origin)
  assert.equal(files.size, 0)
  return {
    page,
    async close() {
      assert(!await page.evaluate(() => window.unexpectedAction))
      assert(page.workers().some(worker => worker.url().startsWith("blob:" + origin)), "Missing Refero worker")
      await context.close()
      assert.equal(errors, 0, "Unexpected request or browser error")
    },
  }
}

const leaves = resource => resource.item[0].item[0].item

// Missing keys represent omitted items. Null here represents a present item
// without an answer, never JSON null in FHIR.
function scenarios(q, qr) {
  const blank = structuredClone(qr)
  delete blank.item
  const unanswered = structuredClone(qr)
  delete leaves(unanswered)[0].answer
  const missing = structuredClone(qr)
  const [, comment] = leaves(q)
  leaves(missing)[0] = { linkId: comment.linkId, text: comment.text, answer: [{ valueString: "Test" }] }

  const required = structuredClone(q)
  delete required.id
  required.url += "-required"
  leaves(required)[0].required = true
  const conditional = structuredClone(q)
  delete conditional.id
  conditional.url += "-conditional"
  const [gate, dependent] = leaves(conditional)
  dependent.enableWhen = [{ question: gate.linkId, operator: "=", answerBoolean: true }]

  const fresh = { flag: false, comment: null }
  return [
    { name: "new", initial: fresh },
    { name: "sparse", qr, initial: { flag: true } },
    { name: "sparse-sync", qr, sync: true, initial: { flag: true, comment: null } },
    { name: "missing", qr: missing, initial: { comment: "Test" } },
    { name: "missing-sync", qr: missing, sync: true, initial: { flag: false, comment: "Test" } },
    { name: "unanswered", qr: unanswered, initial: { flag: null } },
    { name: "unanswered-sync", qr: unanswered, sync: true, initial: { flag: null, comment: null } },
    { name: "empty", qr: blank, initial: {} },
    { name: "empty-sync", qr: blank, sync: true, initial: fresh },
    { name: "required", q: required, initial: fresh },
    { name: "conditional", q: conditional, initial: fresh },
  ]
}

function verifyResponse(state, q, qr, expected) {
  assert.equal(state.resourceType, "QuestionnaireResponse")
  assert.equal(state.status, "in-progress")
  assert.equal(state.language, qr?.language)
  assert.equal(state.questionnaire, qr ? q.url + "|" + q.version : q.url)
  if (!Object.keys(expected).length) return assert(!state.item)
  let current = state
  for (const group of [q.item[0], q.item[0].item[0]]) {
    assert.equal(current.item.length, 1)
    current = current.item[0]
    assert.equal(current.linkId, group.linkId)
    assert.equal(current.text, group.text)
  }
  const [gate, comment] = leaves(q)
  const items = [...current.item]
  for (const [key, definition, type] of [["flag", gate, "valueBoolean"], ["comment", comment, "valueString"]]) {
    if (!(key in expected)) continue
    const item = items.shift()
    assert.equal(item.linkId, definition.linkId)
    assert.equal(item.text, definition.text)
    if (expected[key] === null) assert(!item.answer?.length, "Expected no answer")
    else assert(item.answer?.length === 1 && item.answer[0][type] === expected[key], "Wrong typed answer")
  }
  assert.equal(items.length, 0)
}

async function exercise(page, q, { qr, sync, initial }) {
  await page.evaluate(input => window.mount(input),
    { questionnaire: q, questionnaireResponse: qr, syncQuestionnaireResponse: sync })
  await page.waitForFunction(() => !!window.currentResponse())
  const [flag, comment] = leaves(q)
  const box = page.getByRole("checkbox", { name: flag.text, exact: true })
  const text = page.getByRole("textbox", { name: comment.text, exact: true })
  const check = async expected => {
    verifyResponse(await page.evaluate(() => window.currentResponse()), q, qr, expected)
    const showBox = "flag" in expected
    const showText = "comment" in expected && (!comment.enableWhen || expected.flag)
    assert.equal(await page.getByRole("checkbox").count(), Number(showBox))
    assert.equal(await page.getByRole("textbox").count(), Number(showText))
    if (showBox) assert(await box.isVisible() && (await box.isChecked()) === !!expected.flag)
    if (showText) assert(await text.isVisible() && await text.inputValue() === (expected.comment ?? ""))
  }
  if (Object.keys(initial).length) {
    for (const [level, group] of [[2, q.item[0]], [3, q.item[0].item[0]]]) {
      await page.getByRole("heading", { level, name: group.text, exact: true }).waitFor()
    }
  }
  await check(initial)
  const edited = { ...initial }
  if ("flag" in initial) {
    await box.press("Space")
    edited.flag = !initial.flag
    await page.waitForFunction(value =>
      window.currentResponse().item[0].item[0].item[0].answer?.[0]?.valueBoolean === value, edited.flag)
  }
  if ("comment" in initial) {
    edited.comment = "Test æøå"
    await text.fill(edited.comment)
    await text.blur()
    await page.waitForFunction(value => window.currentResponse().item[0].item[0].item
      .some(item => item.answer?.[0]?.valueString === value), edited.comment)
  }
  await check(edited)
  if (comment.enableWhen) {
    await box.press("Space")
    await text.waitFor({ state: "hidden" })
    await page.waitForFunction(() => !window.currentResponse().item[0].item[0].item[1].answer?.length)
    await check({ flag: false, comment: null })
    await box.press("Space")
    await text.waitFor()
    await check({ flag: true, comment: null })
  }
}

const browser = await chromium.launch({ executablePath: process.env.BRIDGE_CHROMIUM || "/usr/bin/chromium" })
try {
  console.log("Chromium", browser.version())
  let passed = 0
  for (const [language, [qHash, qrHash]] of Object.entries(fixtures)) {
    const q = await readFixture(language, "questionnaire", qHash)
    const qr = await readFixture(language, "response", qrHash)
    assert.equal(q.language, language)
    assert.equal(qr.language, language)
    const renderer = await openRenderer(browser)
    for (const scenario of scenarios(q, qr)) {
      console.log(language, scenario.name)
      await exercise(renderer.page, scenario.q ?? q, scenario)
      passed++
    }
    await renderer.close()
  }
  console.log(passed, "Refero scenarios passed")
} finally {
  await browser.close()
}
