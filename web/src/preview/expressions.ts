import { preview, type Form } from './model.ts'
import { sha256 } from '../api.ts'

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

export async function applyEvaluation(form: Form, reply: { result: string, target: string },
  source: string, date: string): Promise<Evaluation> {
  const { resource, trace, warnings, report } = JSON.parse(reply.result)
  const target = JSON.parse(reply.target)
  const request = JSON.parse(source)
  if (!form.session || target.resourceType !== 'QuestionnaireResponse' || target.status !== 'in-progress'
    || target.questionnaire !== form.canonical || JSON.stringify(target) !== JSON.stringify(resource)
    || report?.operation !== 'expressions' || report.date !== date || report.mode !== 'synthetic-only'
    || report.status !== 'review' || report.clinicalApproval !== false || report.persisted !== false
    || report.clinicalEquivalence !== 'not-assessed' || report.independentValidation !== 'not-run'
    || report.fhirVersion !== '4.0.1' || report.sdcVersion !== '4.0.0' || report.questionnaire !== form.canonical
    || report.sourceSha256 !== await sha256(source) || report.targetSha256 !== await sha256(reply.target)
    || !Array.isArray(trace) || report.traceEntries !== trace.length || !Array.isArray(warnings)
    || ('item' in target && !Array.isArray(target.item))
    || JSON.stringify({ ...target, item: undefined }) !== JSON.stringify({ ...request.response, item: undefined })) {
    throw new Error('Evaluation mismatch')
  }
  const steps = (trace as Step[]).filter(t => t.status !== 'INPUT')
  let next = 0
  const items = form.items.map((item, i) => {
    const decisions = steps.filter(t => ['enableWhen', 'enableWhenExpression'].includes(t.role)
      && t.pointer.startsWith(`/questionnaire/item/${i}/`))
    const [step] = decisions
    const native = request.questionnaire.item[i]
    const gate = native.enableWhen ? ['enableWhen', 'enableWhen/0'] : ['enableWhenExpression', 'extension/0/valueExpression']
    if (decisions.length !== (item.gated ? 1 : 0) || (step && (step.role !== gate[0]
        || step.pointer !== `/questionnaire/item/${i}/${gate[1]}`
        || !['ENABLED', 'DISABLED', 'DISABLED_EMPTY'].includes(step.status)))) {
      throw new Error('Invalid enablement decision')
    }
    const result = target.item?.[next]?.linkId === item.linkId ? target.item[next++] : undefined
    // Java owns initialization and calculations. No other editable answer can
    // appear, change or disappear, including false, zero and a cleared prefill.
    const supplied = request.response.item?.find((x: { linkId: string }) => x.linkId === item.linkId)
    if (!item.readOnly && !(item.prefill && request.phase === 'initialize' && !supplied)
        && JSON.stringify(result) !== JSON.stringify(supplied)) throw new Error('Changed editable answer')
    const answer = result?.answer?.[0]
    // The fixed example can keep the previous calculated item with its stale answer removed.
    const cleared = item.readOnly && supplied && request.phase === 'recalculate' && steps.some(t =>
      t.role === 'calculatedExpression' && t.status === 'CLEARED' && t.pointer === `/questionnaire/item/${i}/extension/0/valueExpression`)
    if (result && (Object.keys(result).some(k => !['linkId', 'text', 'answer'].includes(k))
        || !('answer' in result) && !cleared || cleared && 'answer' in result
        || result.text !== item.text || step && step.status !== 'ENABLED' ||
        'answer' in result && (!Array.isArray(result.answer) || result.answer.length !== 1 || Object.keys(answer).length !== 1
          || (item.type === 'boolean' ? typeof answer.valueBoolean !== 'boolean' : !Number.isInteger(answer.valueInteger)))))
      throw new Error('Invalid returned answer')
    const value = String(answer?.valueBoolean ?? answer?.valueInteger ?? '')
    return { ...item, enabled: !step || step.status === 'ENABLED', rows: [{ ...item.rows[0], value }] }
  })
  const evaluated = { ...form, items }
  if (next !== (target.item?.length ?? 0) || preview(evaluated).invalid) throw new Error('Invalid evaluated response')
  return { form: evaluated, json: reply.target, steps, warnings }
}
