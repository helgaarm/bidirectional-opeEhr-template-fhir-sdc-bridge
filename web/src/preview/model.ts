// Input is an already inspected Questionnaire or a bridge projection. This is
// a second, deliberately smaller boundary for interactive behaviour.
type ObjectValue = Record<string, unknown>
type Coding = { code: string, display?: string, system?: string, version?: string }
type Condition = { source: number, equals: string } | { source: number, exists: boolean }

export type Row = { value: string, unit: string, items: Item[] }
export type Item = {
  linkId: string, title: string, text?: string, type: string, required: boolean, repeats: boolean, readOnly: boolean,
  rows: Row[], options: Coding[], maxLength?: number, issue?: string, condition?: Condition,
  hideDisabled: boolean, gated: boolean, enabled: boolean, prefill: boolean
}
export type Form = { items: Item[], title: string, canonical?: string, issue?: string, session?: ObjectValue }
export const MAX_REPEATS = 10
export const MAX_ROWS = 256

function object(x: unknown): x is ObjectValue {
  return !!x && typeof x === 'object' && !Array.isArray(x)
}
function text(x: unknown): x is string {
  return typeof x === 'string' && !!x.trim()
}
// The draft has no script-specific shaping or direction policy. Refuse ambiguous
// content without trimming or normalizing the accepted answer.
function visible(x: string): boolean {
  return !/[\p{Cf}\u007f-\u009f]/u.test(x) && /[^\s\p{M}\u115f\u1160\u2800\u3164\uffa0]/u.test(x)
}
function integer(x: unknown): x is number {
  return typeof x === 'number' && Number.isInteger(x) && Math.abs(x) <= 2147483647
}
function coding(x: unknown): x is Coding {
  return object(x) && text(x.code) && Object.entries(x).every(([k, v]) =>
    ['system', 'version', 'code', 'display'].includes(k) && text(v) && visible(v))
}
function sameCode(a: Coding, b: Coding) {
  return a.system === b.system && a.code === b.code && a.version === b.version
}

// Support one test against a single, unconditional sibling in this occurrence.
// Never look up answers by caption, across repetitions or through a dependency chain.
function condition(test: unknown, source: ObjectValue[], items: Item[]): Condition | undefined {
  if (!Array.isArray(test) || test.length !== 1 || !object(test[0])) return
  const rule = test[0]
  const i = items.findIndex(item => item.linkId === rule.question)
  const field = items[i]
  if (!field || field.issue || field.repeats || source[i].enableWhen || ['group', 'display'].includes(field.type)
      || Object.keys(rule).length !== 3) return
  if (rule.operator === 'exists' && typeof rule.answerBoolean === 'boolean') {
    return { source: i, exists: rule.answerBoolean }
  }
  if (rule.operator !== '=') return
  if ((field.type === 'boolean' && typeof rule.answerBoolean === 'boolean')
      || (field.type === 'integer' && integer(rule.answerInteger))) {
    return { source: i, equals: String(rule.answerBoolean ?? rule.answerInteger) }
  }
  const wanted = rule.answerCoding
  if (coding(wanted)) {
    const idx = field.options.findIndex(option => sameCode(wanted, option))
    if (idx >= 0) return { source: i, equals: String(idx) }
  }
}

function options(input: unknown) {
  const codes: Coding[] = []
  if (!Array.isArray(input) || !input.length || input.length > 100) return []
  for (const option of input) {
    if (!object(option) || Object.keys(option).length !== 1 || !coding(option.valueCoding)) return []
    const code = option.valueCoding
    if (codes.some(old => sameCode(old, code) || (old.display === code.display && old.code === code.code))) return []
    codes.push(code)
  }
  return codes
}

const fields = new Set(['id', 'linkId', 'code', 'type', 'prefix', 'text', 'required', 'readOnly',
  'repeats', 'maxLength', 'answerOption', 'answerConstraint', 'disabledDisplay', 'enableWhen', 'item'])

function limitation(input: ObjectValue, item: Item, r5: boolean): string | undefined {
  if ('modifierExtension' in input) return 'Modifier extension requires review.'
  if ('extension' in input) {
    const names = Array.isArray(input.extension) ? input.extension.flatMap(x =>
      object(x) && text(x.url) ? [x.url.split('/').pop()] : []) : []
    return 'Extensions require separate review' + (names.length ? ' (' + names.join(', ') + ').' : '.')
  }
  if ('answerValueSet' in input) return 'External value sets are unavailable offline.'
  if ('initial' in input) return 'Static initial answers are outside this preview.'
  if (![r5 ? 'coding' : 'choice', 'group', 'display', 'boolean', 'integer', 'decimal',
        'quantity', 'date', 'text', 'string'].includes(item.type)) return `Unsupported type “${item.type}”.`
  if (!r5 && ('disabledDisplay' in input || 'answerConstraint' in input)) return 'R5 fields on an earlier release.'
  if ('answerConstraint' in input && input.answerConstraint !== 'optionsOnly') return 'Only closed options are supported.'
  if ('disabledDisplay' in input && (!input.enableWhen || (input.disabledDisplay !== 'hidden' && input.disabledDisplay !== 'protected'))) {
    return 'Unsupported conditional display.'
  }
  if (item.type === 'choice' || item.type === 'coding') {
    if (!item.options.length) return 'Needs 1–100 distinct, simple inline Coding options.'
  } else if ('answerOption' in input || 'answerConstraint' in input) return 'Only coded lists are supported.'
  if ('maxLength' in input && (!['text', 'string'].includes(item.type) || !item.maxLength || item.maxLength < 1)) {
    return 'Unsupported length constraint.'
  }
  if (item.type !== 'group' && 'item' in input) return 'Questions with nested items are outside this preview.'
  const unknown = Object.keys(input).find(k => !fields.has(k))
  if (unknown) return `Unsupported field “${unknown}”.`
}

// Inspect even descendants hidden behind an unsupported group or extension.
// A renamed resource must never offer the technical flags as independent answers.
function reservedItems(items: unknown, depth = 1): boolean {
  // The JSON reader already enforces a nesting limit. Beyond the preview
  // depth, parse() independently stops the whole form with a size error.
  return Array.isArray(items) && depth <= 16 && items.some(item => object(item) && (
    (text(item.linkId) && /^bridge-(absent|no-child|empty|reason-[0-9]+)$/i.test(item.linkId.trim())) ||
    (text(item.text) && /^\[bridge\]/i.test(item.text.trimStart())) || reservedItems(item.item, depth + 1)
  ))
}

export function buildForm(q: ObjectValue, release: string, session = false): Form {
  const r5 = release === '5.0.0'
  const title = text(q.title) ? q.title : text(q.name) ? q.name : text(q.id) ? q.id : 'Questionnaire'
  const blocked = (issue: string): Form => ({ title, items: [], issue })
  if (q.resourceType !== 'Questionnaire' || !['4.0.1', '4.3.0', '5.0.0'].includes(release)
      || (session && release !== '4.0.1') || 'fhirVersion' in q) return blocked('Check the Questionnaire and FHIR release.')
  if ([q.id, q.url].some(v => text(v) && /(^|\/)bridge-absence-[0-9a-f]{24}$/i.test(v)) || reservedItems(q.item)) {
    return blocked('Absence choices require a verified mapping. Use Family history for the separate synthetic example.')
  }
  const base = 'http://hl7.org/fhir/StructureDefinition/Questionnaire'
  const meta = object(q.meta) ? q.meta : {}
  if ('security' in meta || 'extension' in meta || 'effectivePeriod' in q
      || (Array.isArray(meta.tag) && meta.tag.some(x => object(x) && (x.code === 'SUBSETTED' || x.code === 'REDACTED')))) {
    return blocked('Security, completeness or period constraints require separate review.')
  }
  const profiles = meta.profile
  if (profiles !== undefined && (!Array.isArray(profiles) || profiles.some(p => p !== base && p !== base + '|' + release))) {
    return blocked('Custom profiles or a conflicting FHIR release require separate review.')
  }
  if (q.status !== 'draft' && q.status !== 'active') return blocked('Only draft and active forms can be previewed.')
  if ('implicitRules' in q || 'modifierExtension' in q || 'contained' in q || (!session && 'extension' in q)) {
    return blocked('Form-level rules or extensions require separate review.')
  }
  if ((q.url !== undefined && (!text(q.url) || /[|#\s]/.test(q.url)))
      || (q.version !== undefined && (!text(q.version) || /[|#\s]/.test(q.version)))) return blocked('Check form identity.')
  const canonical = text(q.url) ? q.url + (q.version ? '|' + q.version : '') : undefined
  const ids = new Set<string>()
  function parse(source: unknown, depth: number, locked: boolean): Item[] {
    if (!Array.isArray(source) || !source.length || depth > 8 || ids.size + source.length > 128) {
      throw new Error('Expected nonempty groups, at most 128 items and at most 8 levels.')
    }
    const items = source.map((raw): Item => {
      if (!object(raw) || !text(raw.type) || !text(raw.linkId) || ids.has(raw.linkId) || ids.size >= 128
          || ['required', 'repeats', 'readOnly'].some(k => k in raw && typeof raw[k] !== 'boolean')) {
        throw new Error('Check item structure, unique link IDs and the 128-item limit.')
      }
      ids.add(raw.linkId)
      const readOnly = locked || raw.readOnly === true
      const title = (text(raw.prefix) ? raw.prefix + ' ' : '') + (text(raw.text) ? raw.text : raw.linkId)
      const extensions = session && Array.isArray(raw.extension) ? raw.extension : []
      const has = (name: string) => extensions.some(e => object(e) && text(e.url) && e.url.endsWith('-' + name))
      const field: Item = {
        linkId: raw.linkId, type: raw.type, text: text(raw.text) ? raw.text : undefined, title, readOnly, repeats: raw.repeats === true,
        required: raw.required === true, maxLength: integer(raw.maxLength) ? raw.maxLength : undefined,
        options: options(raw.answerOption), rows: [], hideDisabled: raw.disabledDisplay === 'hidden',
        gated: session && (!!raw.enableWhen || has('enableWhenExpression')),
        enabled: true, prefill: has('initialExpression')
      }
      if (!session) field.issue = limitation(raw, field, r5)
      field.rows.push({
        value: '', unit: '',
        items: field.type === 'group' && !field.issue ? parse(raw.item, depth + 1, readOnly) : []
      })
      return field
    })
    if (!session) items.forEach((field, i) => {
      if (!field.issue && 'enableWhen' in source[i]) {
        field.condition = condition(source[i].enableWhen, source, items)
        if (!field.condition) field.issue = 'Unsupported enableWhen condition or reference.'
      }
    })
    return items
  }
  try {
    const items = parse(q.item, 1, false)
    return { title, canonical, items, session: session ? q : undefined, issue: r5 && !canonical ? 'FHIR R5 requires a Questionnaire canonical URL.' : undefined }
  } catch (e) {
    return blocked(e instanceof Error ? e.message : 'Invalid Questionnaire.')
  }
}

export function blank(item: Item): Row {
  return { value: '', unit: '', items: item.rows[0].items.map(child => ({ ...child, rows: [blank(child)] })) }
}

// Validated decimal tokens stay out of JavaScript Number. Only this module
// can create a raw token. All keys and all text go through JSON.stringify.
class Decimal {
  value: string
  constructor(value: string) { this.value = value }
}
function serialize(value: unknown, indent = ''): string {
  if (value instanceof Decimal) return value.value
  if (!value || typeof value !== 'object') return JSON.stringify(value)
  const array = Array.isArray(value)
  const pad = indent + '  '
  const lines = Object.entries(value).map(([key, v]) =>
    pad + (array ? '' : JSON.stringify(key) + ': ') + serialize(v, pad))
  return (array ? '[' : '{') + '\n' + lines.join(',\n') + '\n' + indent + (array ? ']' : '}')
}

function answer(item: Item, { value, unit }: Row): ObjectValue | string | undefined {
  if (!value && !unit) return
  if (!text(value) || value.length > 4096 || !visible(value) || /[\u0000-\u0008\u000b-\u001f\ud800-\udfff]/u.test(value)) {
    return 'Enter visible text without formatting controls, up to 4,096 characters.'
  }
  switch (item.type) {
    case 'boolean':
      if (value === 'true' || value === 'false') return { valueBoolean: value === 'true' }
      return 'Select Yes or No.'
    case 'integer':
      if (!/^(?:0|-?[1-9]\d{0,9})$/.test(value) || !integer(Number(value))) return 'Enter a whole number from −2147483647 to 2147483647.'
      return { valueInteger: Number(value) }
    case 'quantity':
    case 'decimal':
      if (value.length > 64 || !/^-?(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value)) return 'Use up to 64 characters, e.g. 12.30.'
      if (item.type === 'decimal') return { valueDecimal: new Decimal(value) }
      if (!text(unit) || unit.trim() !== unit || unit.length > 64 || !visible(unit)
          || /[\u0000-\u001f\u2028\u2029\ud800-\udfff]/u.test(unit)) {
        return 'Enter a visible unit without formatting controls, up to 64 characters.'
      }
      return { valueQuantity: { value: new Decimal(value), unit } }
    case 'date':
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith('0000') || !Number.isFinite(Date.parse(value))
          || !new Date(value).toISOString().startsWith(value)) return 'Enter a valid date as YYYY-MM-DD.'
      return { valueDate: value }
    case 'choice':
    case 'coding': {
      const code = item.options.find((_, i) => String(i) === value)
      return code ? { valueCoding: code } : 'Choose a listed option.'
    }
    case 'string':
    case 'text':
      if (item.maxLength && [...value].length > item.maxLength) return `Use at most ${item.maxLength} characters.`
      return { valueString: value }
    default: return 'Unsupported answer.'
  }
}

export type View = {
  item: Item, disabled: boolean, conflict: boolean,
  rows: { row: Row, children: View[], error?: string }[]
}

export function preview(form: Form) {
  let rows = 0, questions = 0, answered = 0, invalid = 0, unsupported = 0
  const gaps: string[] = []
  function walk(items: Item[], output: ObjectValue[]): View[] {
    return items.map(item => {
      const test = item.condition
      let disabled = !item.enabled
      if (test) {
        const source = items[test.source]
        const row = source.rows[0]
        const result = answer(source, row)
        disabled = typeof result === 'string' || ('exists' in test ? !!result !== test.exists : row.value !== test.equals)
      }
      const view: View = { item, disabled, conflict: false, rows: [] }
      if (item.issue) return view
      if (disabled) {
        view.conflict = hasInput(item)
        if (view.conflict) invalid++
        return view
      }
      if (item.type === 'display') return view
      const base = { linkId: item.linkId, ...(item.text && { text: item.text }) }
      const answers: ObjectValue[] = []
      const start = output.length
      const group = item.type === 'group'
      if (!group) questions++
      for (const row of item.rows) {
        if (group) {
          const nested: ObjectValue[] = []
          const before = gaps.length
          view.rows.push({ row, children: walk(row.items, nested) })
          if (nested.length) output.push({ ...base, item: nested })
          else gaps.length = before // required descendants only apply to a present parent
        } else {
          const result = answer(item, row)
          if (typeof result === 'string') invalid++
          else if (result) answers.push(result)
          view.rows.push({ row, children: [], error: typeof result === 'string' ? result : undefined })
        }
      }
      if (answers.length) {
        answered++
        output.push({ ...base, answer: answers })
      }
      if (item.required && start === output.length) gaps.push(item.title)
      return view
    })
  }
  // Count even inactive branches. An unsupported item cannot become safe
  // simply because the user happens to have disabled its parent.
  function count(item: Item) {
    rows += item.rows.length
    if (item.issue) unsupported++
    for (const row of item.rows) row.items.forEach(count)
  }
  form.items.forEach(count)
  const output: ObjectValue[] = []
  const views = walk(form.items, output)
  const response = { resourceType: 'QuestionnaireResponse', status: 'in-progress',
    ...(form.canonical && { questionnaire: form.canonical }), item: output }
  const json = form.session || form.issue || invalid || unsupported || !answered || rows > MAX_ROWS ? null : serialize(response)
  return { views, rows, questions, answered, gaps, unsupported, invalid, json }
}

export function newRowSize(item: Item): number {
  return 1 + item.rows[0].items.reduce((size, child) => size + newRowSize(child), 0)
}

function hasInput(item: Item): boolean {
  return item.rows.some(row => !!row.value || !!row.unit || row.items.some(hasInput))
}
