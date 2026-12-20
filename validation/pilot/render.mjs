// Two fixed synthetic readings. The caller verifies the pinned form and agreement.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { blank, buildForm, preview } from '../../web/src/preview/model.ts'

const readings = [
  { height: ['171.20'], steps: ['0'], remark: ['Indoor measurement', 'Synthetic record'] },
  { height: ['172.5'], steps: [], remark: ['Second reading'] }
]
const labels = ['One reading', 'Height in centimetres', 'Step count', 'Notes on the reading']
const canonical = 'https://example.org/fhir/Questionnaire/measurement-notes|1.0.0'

// Keep lexical precision across both the stdin and workbench JSON boundaries.
function parse(json) {
  let members = 0
  const parsed = JSON.parse(json, (_, value, token) => {
    if (typeof value === 'number') return JSON.rawJSON(token.source)
    if (value && typeof value === 'object' && !Array.isArray(value)) members += Object.keys(value).length
    return value
  })
  // In valid JSON every colon outside a string denotes a member. Reject overwritten keys.
  assert.equal(json.replace(/"(?:[^"\\]|\\.)*"/g, '').split(':').length - 1, members)
  return parsed
}

function prefilled({ valueQuantity, valueInteger, valueString }) {
  const value = valueQuantity?.value?.rawJSON ?? valueInteger?.rawJSON ?? valueString
  return { items: [], value, unit: valueQuantity?.unit ?? '' }
}

function render(input) {
  assert.deepEqual(Object.keys(input).sort(), ['context', 'draft', 'mapping', 'policies', 'questionnaire'])
  const { questionnaire, mapping, context, draft, policies } = input
  const populated = draft !== null
  assert.deepEqual(policies, populated ? { height: 'read-only', steps: 'when-absent', remark: 'editable' } : null)
  assert.deepEqual([context.subject, context.status, context.authored],
    ['Patient/synthetic-1', 'completed', '2026-12-18T10:30:00+01:00'])
  assert.deepEqual([mapping.id, mapping.version, mapping.fhir, mapping.questionnaire],
    ['synthetic-measurements', '1.0.0', '4.0.1', canonical])
  const quantity = mapping.items[1]
  assert.deepEqual([quantity.unit, quantity.system], ['cm', 'http://unitsofmeasure.org'])

  assert.deepEqual([questionnaire.language, questionnaire.status], ['en', 'draft'])
  assert(!('id' in questionnaire || 'meta' in questionnaire))
  const form = buildForm(questionnaire, mapping.fhir)
  assert.deepEqual([form.title, form.canonical, form.items.length], ['Measurement notes', canonical, 1])
  const [group] = form.items
  const fields = [group, ...group.rows[0].items]
  assert.deepEqual(fields.map(f => f.linkId), ['reading', 'height', 'steps', 'remark'])
  assert.deepEqual(fields.map(f => f.title), labels)
  const shape = f => [f.linkId, f.type, f.required, f.repeats]
  assert.deepEqual(fields.map(shape), mapping.items.map(shape))
  assert(fields.every(f => !f.readOnly))

  group.rows = readings.map((event, index) => {
    const row = blank(group)
    for (const field of row.items) {
      const id = field.linkId
      if (populated) {
        const answers = draft.item[index].item.find(q => q.linkId === id)?.answer
        field.readOnly = policies[id] === 'read-only' || (policies[id] === 'when-absent' && !!answers)
        if (answers) field.rows = answers.map(prefilled)
      } else if (event[id].length) {
        const unit = id === 'height' ? quantity.unit : ''
        field.rows = event[id].map(value => ({ items: [], value, unit }))
      }
    }
    return row
  })

  const view = preview(form)
  assert(view.json && !view.invalid && !view.unsupported && !view.gaps.length)
  assert.deepEqual([view.rows, view.questions, view.answered, view.views[0].rows.length], [9, 6, 5, 2])
  for (const [i, { children }] of view.views[0].rows.entries()) {
    assert.deepEqual(children.map(c => c.item.readOnly), [populated, populated && i === 0, false])
    for (const { item, rows, disabled } of children) {
      assert(!disabled)
      const expected = readings[i][item.linkId]
      assert.deepEqual(rows.map(r => r.row.value), expected.length ? expected : [''])
    }
  }

  const result = parse(view.json)
  assert.deepEqual(Object.keys(result).sort(), ['item', 'questionnaire', 'resourceType', 'status'])
  assert.deepEqual([result.resourceType, result.questionnaire, result.status],
    ['QuestionnaireResponse', canonical, 'in-progress'])
  for (const reading of result.item) {
    for (const item of [reading, ...reading.item]) {
      assert.equal(item.text, fields.find(f => f.linkId === item.linkId).text)
      delete item.text
    }
    const height = reading.item[0].answer[0].valueQuantity
    assert.deepEqual(Object.keys(height).sort(), ['unit', 'value'])
    assert.equal(height.unit, quantity.unit)
    height.code = quantity.unit
    height.system = quantity.system
  }
  result.subject = { reference: context.subject }
  result.authored = populated ? '2026-12-19T10:15:00+01:00' : context.authored
  if (populated) assert.deepEqual(result, draft)
  else result.status = context.status
  return { response: result, previewSha256: createHash('sha256').update(view.json).digest('hex') }
}

try {
  assert.equal(process.argv.length, 2)
  let input = ''
  for await (const chunk of process.stdin.setEncoding('utf8')) {
    input += chunk
    assert(input.length <= 16384)
  }
  process.stdout.write(JSON.stringify(render(parse(input))))
} catch {
  process.exitCode = 1
}
