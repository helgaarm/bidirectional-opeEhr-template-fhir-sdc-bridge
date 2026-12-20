import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'

const ready = { timeout: 30_000 }
const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const form = (page: Page) => page.getByRole('region', { name: 'Questionnaire preview' })
const output = (page: Page) => page.getByRole('complementary', { name: 'Response preview' })
const input = (page: Page, name: string) => form(page).getByRole('textbox', { name, exact: true })
const radio = (page: Page, question: string, name: string) =>
  form(page).getByRole('radiogroup', { name: question, exact: true }).getByRole('radio', { name, exact: true })

async function open(page: Page, model?: string) {
  await page.goto('/')
  await expect(button(page, 'Form preview')).toBeEnabled(ready)
  if (model) {
    await button(page, 'Model library').click()
    await button(page, 'Open ' + model).click()
  }
  if (model !== 'Packet request') await button(page, 'Form preview').click(ready)
  await expect(form(page)).toBeVisible(ready)
}

async function expectDownload(page: Page, model: string) {
  const pending = page.waitForEvent('download')
  await output(page).getByRole('button', { name: 'Download response' }).click()
  const download = await pending
  expect(download.suggestedFilename()).toBe('questionnaire-response.json')
  const expected = new URL(`../../validation/workbench/fhir/${model}-response.json`, import.meta.url)
  expect(await readFile(await download.path(), 'utf8')).toBe(await readFile(expected, 'utf8'))
}

test('projected R4 draft keeps units and false without inventing a canonical', async ({ page }) => {
  await open(page)
  await expect(output(page).getByText(/Unlinked draft/)).toBeVisible()
  for (const [name, value, unit] of [['Systolic pressure', '120', 'mm[Hg]'],
    ['Diastolic pressure', '80', 'mm[Hg]'], ['Pulse rate', '72', '/min']]) {
    await input(page, name).fill(value)
    await input(page, 'Unit for ' + name).fill(unit)
  }
  await radio(page, 'Irregular pulse', 'No').check()
  await expectDownload(page, 'vitals')
})

test('narrow linked R4 draft preserves decimal scale, missing answers and zero', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await open(page, 'Measurement notes')
  await expect(input(page, 'Unit for Height in centimetres')).toHaveAccessibleDescription(/unit is saved as typed/)
  await input(page, 'Height in centimetres').fill('171.20')
  await expect(output(page).getByRole('button', { name: 'Download response' })).toBeDisabled()
  await input(page, 'Unit for Height in centimetres').fill('cm')
  await input(page, 'Step count').fill('0')
  await button(page, 'Add One reading').click()
  await expect(input(page, 'Height in centimetres').nth(1)).toHaveValue('')
  await button(page, 'Remove One reading 2').click()
  await output(page).getByText('View response JSON').click()
  await expect(output(page).getByLabel('Response JSON')).toContainText('171.20')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  await expectDownload(page, 'measurements')
})

test('two readings yield the connected pilot preview before context and coding', async ({ page }) => {
  await open(page, 'Measurement notes')
  const height = input(page, 'Height in centimetres')
  const unit = input(page, 'Unit for Height in centimetres')
  const notes = input(page, 'Notes on the reading')
  await height.fill('171.20')
  await unit.fill('cm')
  await input(page, 'Step count').fill('0')
  await notes.fill('Indoor measurement')
  await button(page, 'Add answer').click()
  await notes.nth(1).fill('Synthetic record')
  await button(page, 'Add One reading').click()
  await height.nth(1).fill('172.5')
  await unit.nth(1).fill('cm')
  await notes.nth(2).fill('Second reading')
  await expect(input(page, 'Step count').nth(1)).toHaveValue('')
  const pending = page.waitForEvent('download')
  await output(page).getByRole('button', { name: 'Download response' }).click()
  const draft = await readFile(await (await pending).path())
  const path = new URL('../../validation/pilot/evidence.json', import.meta.url)
  const evidence = JSON.parse(await readFile(path, 'utf8'))
  expect(createHash('sha256').update(draft).digest('hex')).toBe(evidence.transfer.formPreviewSha256)
})

test('blank repeats disclose the actual draft positions, including zero', async ({ page }) => {
  await open(page, 'Measurement notes')
  await button(page, 'Add One reading').click()
  await input(page, 'Step count').nth(1).fill('0')
  await expect(form(page).getByText('Entry 1 · Omitted while blank')).toBeVisible()
  await expect(form(page).getByText('Entry 2 · Draft position 1')).toBeVisible()
  await form(page).getByRole('button', { name: 'Add answer' }).nth(1).click()
  await input(page, 'Notes on the reading').last().fill('Synthetic note')
  await expect(form(page).getByText('Answer 2 · Draft position 1')).toBeVisible()
  await output(page).getByText('View response JSON').click()
  const { item } = JSON.parse(await output(page).getByLabel('Response JSON').innerText())
  expect(item).toHaveLength(1)
  expect(item[0].item.map((entry: { answer: unknown }) => entry.answer)).toEqual([
    [{ valueInteger: 0 }], [{ valueString: 'Synthetic note' }],
  ])
  await input(page, 'Step count').first().fill('1')
  await expect(form(page).getByText(/Entry 2 · Draft position/)).toHaveCount(0)
})

test('the completed R4 fixture stays separate from the draft and disappears after a release change', async ({ page }) => {
  await open(page, 'Measurement notes')
  await input(page, 'Step count').fill('0')
  await button(page, 'Export').click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('in-progress synthetic draft for FHIR 4.0.1')
  await expect(dialog).toContainText('Completed R4 fixture with its own subject')
  await button(page, 'Close').click()
  await button(page, 'Configure').click()
  await page.getByLabel('Source FHIR release').selectOption('4.3.0')
  await button(page, 'Convert').click()
  await expect(dialog).toHaveCount(0, ready)
  await button(page, 'Export').click()
  await expect(dialog.getByRole('button', { name: /Synthetic example response|Draft QuestionnaireResponse/ })).toHaveCount(0)
})

test('SDC initializes once, refuses disabled answers and recalculates after correction', async ({ page }) => {
  await open(page, 'Packet request')
  const active = 'Is the demo record active?'
  const combined = 'Combine packets?'
  const total = input(page, 'Total packets')
  const save = output(page).getByRole('button', { name: 'Download response' })
  await expect(total).toHaveValue('2', ready)
  await expect(total).toHaveAttribute('readonly', '')
  await expect(radio(page, active, 'No')).toBeChecked()
  await radio(page, combined, 'Yes').check()
  await expect(save).toBeEnabled(ready)
  await input(page, 'Requested packets').fill('1')
  await expect(output(page).getByText(/expression engine stopped/)).toBeVisible(ready)
  await expect(save).toBeDisabled()
  await radio(page, combined, 'Unset').check()
  await expect(total).toHaveValue('1', ready)
  await radio(page, active, 'Yes').check()
  await expect(save).toBeEnabled(ready)
  await expect(radio(page, active, 'Yes')).toBeChecked()
  await expect(form(page).getByText('Disabled by condition')).toHaveCount(2)
  await output(page).getByText('View response JSON').click()
  await expect(output(page).getByLabel('Response JSON')).toContainText('"valueBoolean": true')
})

test('imported choices gate siblings while unsupported rules keep export blocked', async ({ page }) => {
  await open(page, 'Intake constraints')
  const answer = form(page).getByRole('combobox', { name: /Did you list every medicine/ })
  const notes = input(page, 'What do you remember about the medicines you left out?')
  await expect(form(page).getByText(/Unsupported · Extensions/)).toHaveCount(2)
  await expect(notes).toHaveCount(0)
  await answer.selectOption({ label: 'No (missing)' })
  await expect(answer).toHaveAccessibleDescription('Code missing · System https://example.org/fhir/CodeSystem/completeness · Version 1.0.0')
  await notes.fill('Synthetic note')
  await answer.selectOption({ label: 'Yes (all)' })
  await button(page, 'Clear disabled answers').click()
  await expect(notes).toHaveCount(0)
  await expect(output(page).getByText(/Unsupported items/)).toBeVisible()
  await expect(output(page).getByRole('button', { name: 'Download response' })).toBeDisabled()
})

test('a Norwegian form keeps the system and version of each choice in the generic preview', async ({ page }) => {
  await open(page)
  const options = [
    { system: 'https://example.org/first', version: '1', code: 'A', display: 'Første' },
    { system: 'https://example.org/second', version: '2', code: 'A', display: 'Andre' },
  ]
  const source = { resourceType: 'Questionnaire', status: 'draft', language: 'nb', title: 'Syntetisk valg',
    item: [{ linkId: 'test', text: 'Velg svar', type: 'choice', answerOption: options.map(valueCoding => ({ valueCoding })) }] }
  await button(page, 'Import').click()
  await page.getByLabel('Model file').setInputFiles({
    name: 'synthetic.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(source)),
  })
  await page.getByLabel('Source FHIR release').selectOption('4.0.1')
  await button(page, 'Convert').click()
  await button(page, 'Form preview').click(ready)
  const choice = form(page).getByRole('combobox', { name: 'Velg svar' })
  await expect(choice.getByRole('option')).toHaveText([
    'Select an option', 'Første (A) · System https://example.org/first · Version 1',
    'Andre (A) · System https://example.org/second · Version 2',
  ])
  await choice.selectOption('1')
  await expect(choice).toHaveAccessibleDescription('Code A · System https://example.org/second · Version 2')
  await output(page).getByText('View response JSON').click()
  const response = JSON.parse(await output(page).getByLabel('Response JSON').innerText())
  expect(response.item[0].answer).toEqual([{ valueCoding: options[1] }])
})
