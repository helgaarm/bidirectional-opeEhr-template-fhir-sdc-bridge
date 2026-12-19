// A bounded Web Template 2.3 projection experiment, not an OPT/RM parser.
import { check, object, only, readInput, sha } from './input.mjs';

let warning;
function conversionWarning() {
  warning ??= readInput(new URL('../contracts/conversion-warning.json', import.meta.url)).value;
  return structuredClone(warning);
}

const GROUPS = ['COMPOSITION', 'OBSERVATION', 'EVALUATION', 'EVENT', 'CLUSTER'];
const SCALARS = new Map([
  ['DV_TEXT', ['TEXT', 'string']],
  ['DV_BOOLEAN', ['BOOLEAN', 'boolean']],
]);
const NODE_KEYS = ['id', 'rmType', 'nodeId', 'name', 'localizedName', 'localizedNames',
  'localizedDescriptions', 'aqlPath', 'min', 'max', 'inputs', 'children', 'inContext', 'termBindings'];
const label = s => typeof s === 'string' && s.trim().length > 0 && !/[\x00-\x1f]/.test(s);

// Recognize just the two-input, closed-unit shape seen in the public example.
// Keep explicit limits for the local answer checker only. No code-system inference.
function unitLimits(inputs) {
  if (!Array.isArray(inputs) || inputs.length !== 2) return;
  const [magnitude, unit] = inputs;
  if (!only(magnitude, ['type', 'suffix']) || magnitude.type !== 'DECIMAL' ||
      magnitude.suffix !== 'magnitude' || !only(unit, ['type', 'suffix', 'list']) ||
      unit.type !== 'CODED_TEXT' || unit.suffix !== 'unit' || !Array.isArray(unit.list) ||
      !unit.list.length) return;
  const limits = [];
  for (const entry of unit.list) {
    if (!only(entry, ['value', 'label', 'validation']) || !label(entry.value) ||
        entry.label !== entry.value || limits.some(x => x.unit === entry.value) ||
        !only(entry.validation, ['range', 'precision'])) return;
    const { range, precision } = entry.validation;
    const keys = ['min', 'minOp', 'max', 'maxOp'];
    if (!only(range, keys) || range.minOp !== '>=' || range.maxOp !== '<' ||
        !Number.isInteger(range.min) || !Number.isInteger(range.max) || range.min >= range.max ||
        !only(precision, keys) || precision.minOp !== '>=' || precision.maxOp !== '<=' ||
        precision.min !== 1 || precision.max !== 1) return;
    limits.push({ unit: entry.value, minInclusive: range.min, maxExclusive: range.max, decimals: 1 });
  }
  return limits;
}

export function convert({ value: source, sha256 }, preview = false) {
  check(only(source, ['templateId', 'version', 'defaultLanguage', 'languages', 'tree']) &&
    source.version === '2.3' && label(source.templateId) && source.defaultLanguage === 'en' &&
    Array.isArray(source.languages) && source.languages.length === 1 && source.languages[0] === 'en' &&
    source.tree?.rmType === 'COMPOSITION' && source.tree.min === 1 && source.tree.max === 1,
  'unsupported-envelope');

  const nodes = [];
  const losses = [];
  const paths = new Set();
  const links = new Set();
  const aqlPaths = new Set();
  function visit(n, parent, pointer, omitted = false, parentAql = '') {
    check(nodes.length < 256 && object(n) && typeof n.id === 'string' && /^[a-z0-9_]{1,80}$/.test(n.id) &&
      label(n.rmType) && (n.nodeId === undefined || typeof n.nodeId === 'string') &&
      typeof n.aqlPath === 'string' && (parent ? /^\/[A-Za-z0-9_.[\]/-]+$/.test(n.aqlPath) : n.aqlPath === '') &&
      Number.isInteger(n.min) && n.min >= 0 && Number.isInteger(n.max) &&
      (n.max === -1 || n.max >= n.min) && (n.children === undefined || Array.isArray(n.children)),
    'invalid-node');
    const path = parent ? parent + '/' + n.id : n.id;
    check(!paths.has(path), 'ambiguous-path');
    paths.add(path);
    const { nodeId, rmType, min, max, aqlPath } = n;
    const row = { path, pointer, nodeId, rmType, aqlPath, min, max, disposition: 'omitted' };
    nodes.push(row);
    function loss(code, field = '', severity = 'error') {
      losses.push({ severity, code, pointer: pointer + field, path });
    }

    const group = GROUPS.includes(rmType);
    const scalar = SCALARS.get(rmType);
    const text = n.localizedNames?.en ?? n.localizedName ?? n.name;
    const matchingNames = [n.name, n.localizedName, n.localizedNames?.en]
      .every(value => value === undefined || value === text) &&
      (n.localizedNames === undefined || (only(n.localizedNames, ['en']) && label(n.localizedNames.en)));
    const extra = Object.keys(n).filter(k => !NODE_KEYS.includes(k));
    let skip = omitted;
    if (omitted) loss('ancestor-omitted');
    else if (n.inContext !== undefined && n.inContext !== false) {
      loss('context-not-collected', '/inContext');
      skip = true;
    } else if (extra.length) {
      for (const key of extra) loss(key === 'dependsOn' ? 'dependency' : 'unsupported-field',
        '/' + key.replaceAll('~', '~0').replaceAll('/', '~1'));
      skip = true;
    } else if (min > 1 || !(max === 1 || (group && max === -1))) {
      loss('occurrence-bound');
      skip = true;
    } else if (!group && !scalar && rmType !== 'DV_QUANTITY') {
      loss('unsupported-rm-type');
      skip = true;
    } else if (!matchingNames) {
      loss('inconsistent-labels');
      skip = true;
    } else if (!label(text) || !label(nodeId) || (parent && rmType === 'COMPOSITION') ||
        (group ? n.inputs !== undefined : n.children !== undefined)) {
      loss('unsupported-shape');
      skip = true;
    } else if (scalar && (!Array.isArray(n.inputs) || n.inputs.length !== 1 ||
        !only(n.inputs[0], ['type']) || n.inputs[0].type !== scalar[0])) {
      loss('unsupported-input', '/inputs');
      skip = true;
    } else if (rmType === 'DV_QUANTITY') {
      row.limits = unitLimits(n.inputs);
      if (!row.limits) skip = true;
      loss(skip ? 'unsupported-input' : 'quantity-limits-local-only', '/inputs');
    }
    if (n.termBindings !== undefined) loss('terminology-unmapped', '/termBindings');
    if (n.localizedDescriptions !== undefined) loss('description-omitted', '/localizedDescriptions', 'warning');

    if (!skip && parent) {
      const suffix = '[' + nodeId + ']' + (group ? '' : '/value');
      check(aqlPath.startsWith(parentAql + '/') && aqlPath.endsWith(suffix), 'inconsistent-aql-path');
    }
    const children = (n.children ?? []).map((child, i) =>
      visit(child, path, pointer + '/children/' + i, skip, aqlPath)).filter(Boolean);
    if (skip) {
      row.omittedFields = Object.keys(n);
      return;
    }
    if (group && !children.length) {
      loss('empty-group');
      return;
    }
    check(!aqlPaths.has(aqlPath), 'ambiguous-aql-path');
    aqlPaths.add(aqlPath);
    const type = group ? 'group' : scalar?.[1] ?? 'quantity';
    const linkId = 'wt-' + sha(JSON.stringify([source.templateId, path, nodeId, rmType, aqlPath])).slice(0, 32);
    check(!links.has(linkId), 'link-collision');
    links.add(linkId);
    Object.assign(row, { disposition: 'projected', linkId, rule: group ? 'GROUP' : rmType, type });
    return { linkId, text, type, required: min === 1, repeats: max === -1, ...(group && { item: children }) };
  }

  const root = visit(source.tree, '', '/tree');
  const url = 'https://example.org/fhir/Questionnaire/poc-v1-' + sha256;
  const manifest = { algorithm: 'poc-v1', source: { templateId: source.templateId,
    webTemplate: source.version, sha256 }, fhir: '4.0.1', url, nodes };
  const rejected = !root || (!preview && losses.some(x => x.severity === 'error'));
  const groups = nodes.filter(n => n.type === 'group').length;
  const omitted = nodes.filter(n => n.disposition === 'omitted').length;
  const errors = losses.filter(l => l.severity === 'error').length;
  const coverage = { nodes: nodes.length, groups, questions: nodes.length - groups - omitted,
    omitted, errors, warnings: losses.length - errors };
  const result = {
    engineVersion: 'poc-v1',
    scope: 'bounded-form-projection',
    mode: preview ? 'preview' : 'strict',
    status: rejected ? 'rejected' : preview ? 'preview' : 'subset',
    coverage,
    semanticCoverage: { status: 'not-assessed' },
    validation: { status: 'not-run', reason: 'Independent checks are external to conversion' },
    conformanceClaims: [],
    compositionGenerated: false,
    manifest,
    losses,
    report: { operationOutcome: conversionWarning() },
  };
  if (!rejected) result.questionnaire = {
    resourceType: 'Questionnaire', url, status: 'draft', experimental: true, language: 'en', item: [root],
  };
  return result;
}
