import { readFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';

let expected;

// Check the entire notice, including the warning text, before summarizing its code.
export function requireCode(outcome) {
  expected ??= JSON.parse(readFileSync(new URL('../../contracts/conversion-warning.json', import.meta.url), 'utf8'));
  if (!isDeepStrictEqual(outcome, expected)) throw new Error();
  return expected.issue[0].details.coding[0].code;
}
