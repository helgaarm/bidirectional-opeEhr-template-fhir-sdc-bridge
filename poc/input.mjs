import { createHash } from 'node:crypto';
import { closeSync, constants, fstatSync, openSync, readSync } from 'node:fs';

export const sha = data => createHash('sha256').update(data).digest('hex');
export const object = value => value !== null && typeof value === 'object' && !Array.isArray(value);
export const only = (value, keys) => object(value) && Object.keys(value).every(key => keys.includes(key));

export class Refusal extends Error {}
export function check(ok, code) {
  if (!ok) throw new Refusal(code);
}

const MAX_BYTES = 128 * 1024;

// Let JSON.parse check syntax. Inspect the original tokens too, before using any
// decoded object. JSON.parse alone collapses duplicate members and rounds numbers.
export function decode(bytes) {
  check(bytes.length <= MAX_BYTES, 'size');
  const text = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  const value = JSON.parse(text);
  const stack = [];
  const tokens = /"(?:[^"\\]|\\.)*"\s*:?|[{}[\]]|-?[0-9][0-9.eE+-]*/gs;
  for (const [token] of text.matchAll(tokens)) {
    if (token === '{' || token === '[') {
      stack.push(new Set());
      check(stack.length <= 32, 'depth');
    } else if (token === '}' || token === ']') {
      stack.pop();
    } else if (token.startsWith('"')) {
      const key = token.endsWith(':');
      const s = JSON.parse(key ? token.slice(0, -1) : token);
      check(s.length <= 4096 && s.isWellFormed(), 'string');
      if (key) {
        check(!stack.at(-1).has(s), 'duplicate-key');
        stack.at(-1).add(s);
      }
    } else {
      // The experiment needs only small integers and exact lexical tenths.
      check(/^-?\d{1,9}(\.\d)?$/.test(token) && String(Number(token)) === token, 'number');
    }
  }
  return value;
}

export function readInput(file) {
  const fd = openSync(file, constants.O_RDONLY | constants.O_NONBLOCK | constants.O_NOFOLLOW);
  try {
    const stat = fstatSync(fd);
    check(stat.isFile() && stat.size <= MAX_BYTES, 'file');
    const bytes = Buffer.alloc(stat.size + 1);
    check(readSync(fd, bytes) === stat.size, 'short-or-changing-file');
    const data = bytes.subarray(0, stat.size);
    return { value: decode(data), sha256: sha(data) };
  } finally {
    closeSync(fd);
  }
}
