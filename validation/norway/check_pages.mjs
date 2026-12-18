// Optional private replay using the workbench's pinned Playwright. No server or persistent output.
import { createHash } from "node:crypto"
import { constants, closeSync, fstatSync, lstatSync, openSync, readFileSync } from "node:fs"
import { createRequire } from "node:module"
import { join } from "node:path"

const { chromium } = createRequire(new URL("../../web/package.json", import.meta.url))("@playwright/test")
const expected = JSON.parse(readFileSync(new URL("./context-evidence.json", import.meta.url)))
const folder = process.argv[2]

function check(value) {
  if (!value) throw new Error("Private page check failed")
}

function locked(name) {
  const handle = openSync(join(folder, name), constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK)
  try {
    const info = fstatSync(handle)
    check(info.isFile() && !(info.mode & 0o077) && info.size <= 1024 * 1024)
    const bytes = readFileSync(handle)
    check(createHash("sha256").update(bytes).digest("hex") === expected.fileSha256[name])
    return bytes.toString("utf8")
  } finally {
    closeSync(handle)
  }
}

async function inspect(browser, cid, evidence) {
  const context = await browser.newContext({ javaScriptEnabled: false, offline: true, serviceWorkers: "block" })
  let requests = 0
  context.on("request", () => { requests++ })
  await context.route("**/*", route => route.abort())
  const page = await context.newPage()
  page.setDefaultTimeout(10000)
  await page.setContent(locked(cid + ".html"))
  const form = JSON.parse(locked("Questionnaire-" + cid + ".json"))
  const sequence = []
  function visit(item) {
    sequence.push(item.linkId)
    item.item?.forEach(visit)
  }
  form.item.forEach(visit)
  const { inventory, questionNotes, groupNotes } = evidence
  for (const [width, media] of [[1280, "screen"], [360, "screen"], [720, "print"]]) {
    await page.setViewportSize({ width, height: 850 })
    await page.emulateMedia({ media })
    const view = await page.evaluate(() => ({
      nb: document.documentElement.lang === "nb",
      overflow: document.documentElement.scrollWidth > innerWidth,
      active: !!document.querySelector("a,script,input,button,textarea,form,select,iframe,object,img,svg,[contenteditable]"),
      styled: getComputedStyle(document.querySelector("main")).maxWidth !== "none",
      hidden: [...document.querySelectorAll("aside,article,section")].some(e => !e.getClientRects().length),
      questions: document.querySelectorAll("article").length,
      notes: document.querySelectorAll("aside").length,
      ids: [...document.querySelectorAll("small")].filter(e => e.textContent.startsWith("linkId "))
        .map(e => e.querySelector("code").textContent)
    }))
    check(view.nb && view.styled && !view.hidden && !view.overflow && !view.active)
    check(view.questions === inventory.questions && view.notes === questionNotes + groupNotes)
    check(JSON.stringify(view.ids) === JSON.stringify(sequence))
  }
  const pdf = await page.pdf({ format: "A4" })
  check(pdf.subarray(0, 5).toString() === "%PDF-" && requests === 0)
  await context.close()
}

let browser
try {
  const info = lstatSync(folder)
  check(info.isDirectory() && !(info.mode & 0o077) && info.uid === process.getuid())
  browser = await chromium.launch({ executablePath: process.env.BRIDGE_CHROMIUM })
  for (const [cid, evidence] of Object.entries(expected.drafts)) await inspect(browser, cid, evidence)
  console.log("Both pages passed offline desktop, mobile and print checks in Chromium " + browser.version())
} catch {
  console.error("Check the private directory, recorded hashes, HTML layout and local Chromium installation.")
  process.exitCode = 1
} finally {
  await browser?.close()
}
