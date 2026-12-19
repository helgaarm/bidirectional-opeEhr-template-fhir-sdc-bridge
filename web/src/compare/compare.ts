// Operates on replayed workbench results. Neither envelope is an input to the return conversion.
export interface Trip {
  source: string
  format: string
  release: string
  mode: 'strict' | 'extended'
  date: string
  language?: string
  target: string
  result: string
  formats: boolean
}

export function returnCommand({ format, release, mode, date, target, formats }: Trip) {
  if (!target || (format === 'fhir' && !formats)) return null
  return {
    op: 'convert', format: format === 'fhir' ? 'opt14' : 'fhir', source: target,
    release: format === 'wt' ? '4.0.1' : release, mode, date,
  }
}

type Fields = Record<string, unknown>
type Label = { language: string, text: string }
type Clinical = Fields & {
  id: string
  parentId?: string
  rmClass: string
  path?: string
  labels?: Label[]
  values?: Fields[]
}
interface Form extends Fields {
  item?: Item[]
}
interface Item extends Form {
  linkId: string
  text?: string
  type: string
}
interface Envelope {
  report: {
    id: string
    status: string
    source: { format: string, version: string, sha256: string }
    target: { format: string, version: string, sha256?: string }
  }
  canonical: {
    sources: { artifactId?: string }[]
    metadata: { language: string, title: Label[] }
    clinical: { nodes: Clinical[] }
  }
  manifest: {
    items: { disposition: string, linkId: string, targetId: string, path: string, pointer: string }[]
    nodes: { disposition: string, linkId: string, sourceId: string, path: string }[]
  }
  opt?: { sha256: string, templateId: string }
}

export interface Location {
  id: string
  pointer: string
  label: string
  type: string
}
interface Entry {
  location: Location
  parent?: string
  fields: Fields
}
export interface Difference {
  field: string
  dimension: string
  // Each present value is JSON text. Absence is null, distinct from the JSON text "null".
  before: string | null
  after: string | null
}
export interface Pair {
  source: Location | null
  returned: Location | null
  via?: string
  status: 'source only' | 'return only' | 'changed' | 'unchanged'
  differences: Difference[]
}

function check(condition: unknown): asserts condition {
  if (!condition) throw new Error('Inconsistent round-trip evidence')
}

// The browser's Number can lose digits and scale. Read the original token or refuse comparison.
class NumericToken {
  text: string
  constructor(text: string) { this.text = text }
}

function read(text: string) {
  return JSON.parse(text.replace(/^\uFEFF/, ''), (_, value: unknown, context?: { source?: string }) => {
    if (typeof value !== 'number') return value
    check(context?.source)
    return new NumericToken(context.source)
  })
}

function render(value: unknown): string {
  if (value instanceof NumericToken) return value.text
  if (Array.isArray(value)) return '[' + value.map(render).join(', ') + ']'
  if (value && typeof value === 'object') {
    const fields = value as Fields
    return '{' + Object.keys(fields).sort().map(k => JSON.stringify(k) + ': ' + render(fields[k])).join(', ') + '}'
  }
  return JSON.stringify(value)
}

function unique<T>(values: T[], key: (value: T) => string) {
  const index = new Map<string, T>()
  for (const value of values) {
    const id = key(value)
    check(id && !index.has(id))
    index.set(id, value)
  }
  return index
}

function form(text: string) {
  const { item, ...metadata }: Form = read(text)
  const rows: Entry[] = []
  function walk(items: Item[] = [], pointer = '', parent?: string) {
    for (const [order, { item, ...fields }] of items.entries()) {
      const id = fields.linkId
      const location = { id, label: fields.text || id, type: fields.type, pointer: pointer + '/item/' + order }
      rows.push({ location, parent, fields: { ...fields, order } })
      walk(item, location.pointer, id)
    }
  }
  walk(item)
  return { metadata, nodes: unique(rows, row => row.location.id) }
}

// ClinicalForms binds owner and value to one question. Join on the exact value path or
// group path from the reverse manifest, never on the shared question label or its order.
function questionnaires(source: string, returned: string, first: Envelope, second: Envelope) {
  const left = form(source)
  const right = form(returned)
  const projected = first.manifest.items.filter(i => i.disposition === 'projected')
  const paths = unique(projected, i => i.path)
  unique(projected, i => i.linkId)
  const results = unique(second.manifest.nodes.filter(n => n.disposition === 'projected'), n => n.path)
  const links = new Map<string, { id: string, via: string }>()
  for (const { linkId, path, pointer } of paths.values()) {
    check(left.nodes.get(linkId)?.location.pointer === pointer)
    const match = results.get(path)
    if (match) links.set(linkId, { id: match.linkId, via: path })
  }
  return compareNodes(left, right, links)
}

function labels(values: Label[]) {
  return values.map(({ language, text }) => ({ language, text }))
}

function graph(envelope: Envelope, language?: string) {
  const model = envelope.canonical
  const origin = envelope.opt ? envelope.report.target : envelope.report.source
  const metadata = {
    format: origin.format, version: origin.version,
    artifactId: envelope.opt ? envelope.opt.templateId : model.sources[0].artifactId,
    language: model.metadata.language, title: labels(model.metadata.title),
  }
  const rows = model.clinical.nodes.map((node, i) => {
    // Import references and preservation payloads have no counterpart in the returned OPT.
    const { id, parentId, sourceRefs, constructIds, ...fields } = node
    if (node.labels) fields.labels = labels(node.labels)
    if (node.values) fields.values = node.values.map(({ sourceRefs, ...literal }) => literal)
    const name = node.labels?.find(l => l.language === (language || model.metadata.language))
    const label = name?.text || node.labels?.[0]?.text || node.rmClass
    return { location: { id, label, type: node.rmClass, pointer: '/clinical/nodes/' + i }, parent: parentId, fields }
  })
  return { metadata, nodes: unique(rows, row => row.location.id) }
}

function clinical(first: Envelope, second: Envelope, trip: Trip) {
  const left = graph(first, trip.language)
  const right = graph(second)
  const items = unique(second.manifest.items.filter(i => i.disposition === 'projected'), i => i.linkId)
  const links = new Map<string, { id: string, via: string }>()
  for (const { sourceId, disposition, linkId } of first.manifest.nodes) {
    if (disposition !== 'projected') continue
    const item = items.get(linkId)
    if (!item) continue
    const source = left.nodes.get(sourceId)
    const value = right.nodes.get(item.targetId)
    check(source && value && value.fields.path === item.path && !links.has(sourceId))
    const owner = value.parent ? right.nodes.get(value.parent) : undefined
    if (source.fields.rmClass === 'ELEMENT') {
      check(value.fields.attribute === 'value' && owner?.fields.rmClass === 'ELEMENT')
      links.set(sourceId, { id: owner.location.id, via: linkId })
    } else {
      // WT flattens the ELEMENT/value boundary. Show the answer count separately
      // from the DV count inside each issued ELEMENT, which is always 1..1.
      if (trip.format === 'wt' && value.fields.attribute === 'value') {
        check(owner?.fields.rmClass === 'ELEMENT')
        source.fields.answerOccurrences = source.fields.occurrences
        delete source.fields.occurrences
        value.fields.answerOccurrences = owner.fields.occurrences
      }
      links.set(sourceId, { id: item.targetId, via: linkId })
    }
  }
  return compareNodes(left, right, links)
}

const dimensions: Record<string, string[]> = {
  Structure: ['type', 'rmClass', 'attribute', 'parent', 'order', 'typeAlternatives', 'choiceGroup'],
  Constraints: ['occurrences', 'answerOccurrences', 'existence', 'cardinality', 'quantity', 'precision', 'range',
    'values', 'pattern', 'nullPolicy', 'nullFlavours', 'required', 'repeats', 'maxLength', 'answerOption',
    'answerValueSet', 'answerConstraint'],
  Terminology: ['semantics', 'code', 'definition'],
  Behaviour: ['initial', 'enableWhen', 'enableBehavior', 'extension', 'modifierExtension', 'readOnly', 'expressionIds'],
  Presentation: ['text', 'title', 'prefix', 'name', 'labels', 'language'],
  Identity: ['id', 'nodeId', 'linkId', 'path', 'archetypeId', 'url', 'identifier', 'artifactId', 'format', 'version'],
}

function differences(source: Fields = {}, returned: Fields = {}) {
  const changes: Difference[] = []
  for (const field of [...new Set([...Object.keys(source), ...Object.keys(returned)])].sort()) {
    const text = (fields: Fields) => Object.hasOwn(fields, field) && fields[field] !== undefined ? render(fields[field]) : null
    const before = text(source), after = text(returned)
    if (before === after) continue
    const dimension = Object.keys(dimensions).find(key => dimensions[key].includes(field)) || 'Other'
    changes.push({ field, dimension, before, after })
  }
  return changes
}

type Model = { metadata: Fields, nodes: Map<string, Entry> }

function compareNodes(left: Model, right: Model, links: Map<string, { id: string, via: string }>) {
  const seen = new Set<string>()
  const pairs: Pair[] = []
  function add(a?: Entry, b?: Entry, via?: string) {
    const changes = differences(a?.fields, b?.fields)
    if ((a?.parent || b?.parent) && !(a?.parent && b?.parent && links.get(a.parent)?.id === b.parent)) {
      changes.unshift({ field: 'parent', dimension: 'Structure',
        before: a?.parent ? render(a.parent) : null, after: b?.parent ? render(b.parent) : null })
    }
    pairs.push({
      source: a?.location ?? null, returned: b?.location ?? null, via,
      status: !a ? 'return only' : !b ? 'source only' : changes.length ? 'changed' : 'unchanged',
      differences: changes,
    })
  }
  for (const [key, original] of left.nodes) {
    const match = links.get(key)
    if (match) {
      check(right.nodes.has(match.id) && !seen.has(match.id))
      seen.add(match.id)
      add(original, right.nodes.get(match.id), match.via)
    } else add(original)
  }
  check(seen.size === links.size)
  for (const [id, node] of right.nodes) if (!seen.has(id)) add(undefined, node)
  return {
    counts: { source: left.nodes.size, returned: right.nodes.size, aligned: seen.size,
      sourceOnly: left.nodes.size - seen.size, returnOnly: right.nodes.size - seen.size },
    metadata: differences(left.metadata, right.metadata), pairs,
  }
}

async function sha256(raw: string) {
  const bytes = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(raw))
  return Array.from(new Uint8Array(bytes), n => n.toString(16).padStart(2, '0')).join('')
}

export async function compare(trip: Trip, back: { result: string, target: string }) {
  const first: Envelope = read(trip.result)
  const second: Envelope = read(back.result)
  const command = returnCommand(trip)
  const isForm = trip.format === 'fhir'
  const [source, intermediate, returned] = await Promise.all([trip.source, trip.target, back.target].map(sha256))
  check(command && back.target && first.report.status === 'review' && second.report.status === 'review')
  check(source === first.report.source.sha256 && intermediate === second.report.source.sha256)
  check(intermediate === (first.opt?.sha256 ?? first.report.target.sha256))
  check(returned === (second.opt?.sha256 ?? second.report.target.sha256))
  check((isForm ? first.report.source : first.report.target).version === command.release)
  check((isForm ? second.report.target : second.report.source).version === command.release)
  return {
    scope: isForm ? 'Questionnaire JSON' : 'Canonical clinical nodes and selected metadata of the draft OPT proposal',
    release: command.release, mode: trip.mode, date: trip.date,
    firstRun: first.report.id, returnRun: second.report.id,
    sha256: { source, intermediate, returned },
    sourceReconstruction: 'not-used', clinicalEquivalence: 'not-assessed',
    behaviouralEquivalence: 'not-tested', presentationEquivalence: 'not-tested',
    ...(isForm
      ? questionnaires(trip.source, back.target, first, second)
      : clinical(first, second, trip)),
  }
}

export type Comparison = Awaited<ReturnType<typeof compare>>
