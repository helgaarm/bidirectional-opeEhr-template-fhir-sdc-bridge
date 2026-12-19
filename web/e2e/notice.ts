import { readFileSync } from "node:fs"
import { expect, type Page } from "@playwright/test"

const expected = JSON.parse(readFileSync(new URL("../../contracts/conversion-warning.json", import.meta.url), "utf8"))
const messages = JSON.parse(readFileSync(new URL("../../contracts/conversion-warning-display.json", import.meta.url), "utf8"))
export const notice = (page: Page) => page.getByRole("note", { name: "Conversion warning" })

type Language = "en" | "nb" | "nn"

export async function checkDisplay(page: Page, lang: Language) {
  const { coding } = expected.issue[0].details
  await expect(notice(page)).toHaveCount(1)
  await expect(notice(page)).toBeVisible()
  await expect(notice(page)).toHaveText(messages[lang])
  await expect(notice(page).locator("span")).toHaveAttribute("lang", lang)
  await expect(notice(page)).toHaveAttribute("data-code", coding[0].code)
}

export async function checkNotice(page: Page, report: { operationOutcome?: unknown }, lang: Language = "en") {
  expect(report.operationOutcome).toEqual(expected)
  await checkDisplay(page, lang)
}
