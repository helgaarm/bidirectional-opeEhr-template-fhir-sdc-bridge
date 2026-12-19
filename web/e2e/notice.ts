import { readFileSync } from "node:fs"
import { expect, type Page } from "@playwright/test"

const expected = JSON.parse(readFileSync(new URL("../../contracts/conversion-warning.json", import.meta.url), "utf8"))
export const notice = (page: Page) => page.getByRole("note", { name: "Conversion warning" })

export async function checkNotice(page: Page, report: { operationOutcome?: unknown }) {
  expect(report.operationOutcome).toEqual(expected)
  const { text, coding } = expected.issue[0].details
  await expect(notice(page)).toBeVisible()
  await expect(notice(page)).toHaveText(text)
  await expect(notice(page)).toHaveAttribute("data-code", coding[0].code)
}
