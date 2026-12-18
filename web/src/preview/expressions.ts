import { preview, type Form } from './model.ts'

type Step = { role: string, status: string, pointer: string }
export type Evaluation = { form: Form, json: string, steps: Step[], warnings: string[] }

// Called only for the bundled M6 input, never for a definition upload.
// Retain original metadata, order, and previous calculated answers. The
// server decides whether a calculation is stale or a branch is disabled.
export function expressionRequest(source: string, form: Form, initialize: boolean) {
  const request = JSON.parse(source)
  if (!form.session || form.issue || preview(form).invalid || request.phase !== 'initialize'
      || request.sdcVersion !== '4.0.0' || JSON.stringify(request.questionnaire) !== JSON.stringify(form.session)
      || form.canonical !== request.response.questionnaire
      || request.questionnaire.item.length !== form.items.length
      || form.items.some((item, i) => {
        const raw = request.questionnaire.item[i]
        return raw.linkId !== item.linkId || raw.text !== item.text || raw.type !== item.type
          || !!raw.readOnly !== item.readOnly || !['integer', 'boolean'].includes(item.type)
      })) throw new Error('Session mismatch')
  if (initialize) return source
  request.phase = 'recalculate'
  const items = []
  for (const item of form.items) {
    const { value } = item.rows[0]
    if (!value) continue
    const answer = item.type === 'integer' ? { valueInteger: Number(value) } : { valueBoolean: value === 'true' }
    items.push({ linkId: item.linkId, text: item.text, answer: [answer] })
  }
  if (items.length) request.response.item = items
  else delete request.response.item
  return JSON.stringify(request)
}

export function applyEvaluation(form: Form, reply: { result: string, target: string }): Evaluation {
  const { resource, trace, warnings } = JSON.parse(reply.result)
  const target = JSON.parse(reply.target)
  if (!form.session || target.resourceType !== 'QuestionnaireResponse' || target.status !== 'in-progress'
    || target.questionnaire !== form.canonical || JSON.stringify(target) !== JSON.stringify(resource)) {
    throw new Error('Evaluation mismatch')
  }
  const steps = (trace as Step[]).filter(t => t.status !== 'INPUT')
  const items = form.items.map((item, i) => {
    const step = steps.find(t => ['enableWhen', 'enableWhenExpression'].includes(t.role)
      && t.pointer.startsWith(`/questionnaire/item/${i}/`))
    if (item.gated !== !!step || (step && !['ENABLED', 'DISABLED', 'DISABLED_EMPTY'].includes(step.status))) {
      throw new Error('Missing enablement decision')
    }
    const result = target.item?.find((x: { linkId: string }) => x.linkId === item.linkId)
    const answer = result?.answer?.[0]
    const value = String(answer?.valueBoolean ?? answer?.valueInteger ?? '')
    return { ...item, enabled: !step || step.status === 'ENABLED', rows: [{ ...item.rows[0], value }] }
  })
  return { form: { ...form, items }, json: reply.target, steps, warnings }
}
