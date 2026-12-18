import { check, object, only } from './input.mjs';

const fields = { boolean: 'valueBoolean', string: 'valueString', quantity: 'valueQuantity' };

export function answer({ questionnaire, manifest }, values) {
  check(object(values), 'answers');
  const unused = new Set(Object.keys(values));
  const rows = new Map(manifest.nodes.map(row => [row.linkId, row]));
  function build(questions) {
    const items = [];
    for (const { linkId, type, item } of questions) {
      const { path } = rows.get(linkId);
      if (type === 'group') {
        const children = build(item);
        if (children.length) items.push({ linkId, item: children });
      } else if (unused.delete(path)) {
        items.push({ linkId, answer: [{ [fields[type]]: values[path] }] });
      }
    }
    return items;
  }
  const item = build(questionnaire.item);
  check(!unused.size, 'unknown-answer-path');
  return { resourceType: 'QuestionnaireResponse', status: 'completed', questionnaire: questionnaire.url, item };
}

function checkedValue(row, value) {
  if (row.type === 'quantity') {
    check(only(value, ['value', 'unit']) && typeof value.value === 'number', 'quantity');
    const limit = row.limits.find(entry => entry.unit === value.unit);
    check(limit && limit.minInclusive <= value.value && value.value < limit.maxExclusive &&
      /^-?\d+\.\d$/.test(String(value.value)), 'unit-range-or-precision');
    return { magnitude: value.value, units: value.unit };
  }
  if (row.type === 'string') {
    check(typeof value === 'string' && value.trim() && !/[\x00-\x1f\u2028\u2029]/.test(value), 'string-answer');
  } else check(typeof value === 'boolean', 'boolean-answer');
  return { value };
}

// Require a fresh conversion of the same source bytes. No supplied manifest is trusted.
export function project({ questionnaire, manifest }, response) {
  check(only(response, ['resourceType', 'status', 'questionnaire', 'item']) &&
    response.resourceType === 'QuestionnaireResponse' && response.status === 'completed' &&
    response.questionnaire === questionnaire.url, 'response-envelope');
  const rows = new Map(manifest.nodes.map(row => [row.linkId, row]));
  const values = [];
  function walk(items, questions) {
    check(Array.isArray(items) && items.length, 'empty-response-group');
    let i = 0;
    for (const q of questions) {
      if (items[i]?.linkId !== q.linkId) {
        check(!q.required, 'required-item');
        continue;
      }
      const entry = items[i++];
      if (q.type === 'group') {
        check(only(entry, ['linkId', 'item']), 'group');
        walk(entry.item, q.item);
      } else {
        const field = fields[q.type];
        check(only(entry, ['linkId', 'answer']) && Array.isArray(entry.answer) && entry.answer.length === 1 &&
          only(entry.answer[0], [field]), 'single-answer');
        const row = rows.get(q.linkId);
        values.push({ path: row.path, aqlPath: row.aqlPath, rmType: row.rmType,
          ...checkedValue(row, entry.answer[0][field]) });
      }
    }
    check(i === items.length, 'repeated-unknown-or-unordered-item');
  }
  walk(response.item, questionnaire.item);
  return values;
}
