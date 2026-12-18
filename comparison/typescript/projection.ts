// Narrow views over the two upstream return types, including runtime extensions.
// These snapshots deliberately keep C_OBJECT occurrences separate from C_ATTRIBUTE.
type Interval = {
  lower?: number
  upper?: number
  lower_included?: boolean
  upper_included?: boolean
  upper_unbounded?: boolean
}
type Attribute = {
  rm_attribute_name: string
  existence?: Interval
  cardinality?: { interval?: Interval, is_ordered?: boolean, is_unique?: boolean }
  children?: Constraint[]
}
type Constraint = {
  rm_type_name: string
  node_id?: string
  archetype_ref?: string
  term_archetype_scope?: string
  occurrences?: Interval
  attributes?: Attribute[]
  list?: {units: string, magnitude?: Interval, precision?: Interval}[]
  code_list?: string[]
  terminology_id?: string
  includes?: unknown[]
  excludes?: unknown[]
}
type Template = {
  definition: Constraint
  archetype_id?: {value?: string}
  uid?: unknown
  description?: unknown
  original_language?: string
  rm_release?: string
}
type WebNode = {
  aqlPath: string
  nodeId?: string
  rmType: string
  min: number
  max: number
  children?: WebNode[]
  inputs?: {
    suffix?: string
    terminology?: string
    validation?: unknown
    list?: {value: string, validation?: unknown}[]
  }[]
}
type WebTemplate = {
  templateId: string
  version?: string
  tree: WebNode
}

// These paths are unique only for the selected branches in the comparison corpus.
const event = '/content/data/events'
const item = event + '/data/items'
const targets = new Set(['/content', event, item, item + '/value', item + '/value/defining_code'])

function bounds(interval?: Interval) {
  if (!interval) return undefined
  return { min: interval.lower, max: interval.upper_unbounded ? -1 : interval.upper }
}

export function inspectModel(model: Template) {
  const nodes: object[] = []
  const slots: object[] = []
  function visit(node: Constraint, path: string, attribute?: Attribute) {
    if (node.constructor.name === 'ARCHETYPE_SLOT') {
      slots.push({ path, nodeId: node.node_id, includeCount: node.includes?.length ?? 0,
        excludeCount: node.excludes?.length ?? 0 })
    }
    if (targets.has(path)) {
      const card = attribute?.cardinality
      nodes.push({
        path, rmType: node.rm_type_name, nodeId: node.node_id,
        nativeClass: node.constructor.name, scope: node.term_archetype_scope,
        ...bounds(node.occurrences),
        existence: bounds(attribute?.existence),
        cardinality: bounds(card?.interval), ordered: card?.is_ordered, unique: card?.is_unique,
        units: node.rm_type_name === 'DV_QUANTITY' ? node.list?.map(({units, magnitude, precision}) => ({
          unit: units, ...bounds(magnitude),
          minInclusive: magnitude?.lower_included,
          maxInclusive: magnitude?.upper_included,
          precision: precision && precision.lower === precision.upper &&
            precision.lower_included && precision.upper_included ? precision.lower : undefined
        })) : undefined,
        codes: node.code_list, terminology: node.terminology_id
      })
    }
    for (const attr of node.attributes ?? []) {
      for (const child of attr.children ?? []) visit(child, path + '/' + attr.rm_attribute_name, attr)
    }
  }
  visit(model.definition, '')
  return {
    templateId: model.archetype_id?.value,
    rootRmType: model.definition.rm_type_name, rootArchetypeId: model.definition.archetype_ref,
    language: model.original_language, rmRelease: model.rm_release,
    hasUid: model.uid != null, hasDescription: model.description != null,
    nodes, slots
  }
}

export function inspectWebTemplate(wt: WebTemplate) {
  const nodes: object[] = []
  function visit(node: WebNode) {
    // Filter only, retaining the native path and predicates in the evidence.
    const path = node.aqlPath.replace(/\[[^\]]*\]/g, '')
    if (targets.has(path)) {
      const input = (suffix: string) => node.inputs?.find(i => i.suffix === suffix)
      const code = input('code')
      nodes.push({
        path: node.aqlPath, rmType: node.rmType, nodeId: node.nodeId,
        min: node.min, max: node.max,
        magnitudeValidation: input('magnitude')?.validation,
        units: input('unit')?.list?.map(({value, validation}) => ({unit: value, validation})),
        codes: code?.list?.map(i => i.value), terminology: code?.terminology
      })
    }
    for (const child of node.children ?? []) visit(child)
  }
  visit(wt.tree)
  return { templateId: wt.templateId, version: wt.version, nodes }
}
