import { readSync } from 'node:fs';
import { requireCode } from '../../../examples/notice/bridge-notice.mjs';
import { decode } from '../../../poc/input.mjs';

try {
  if (process.argv.length !== 2) throw new Error();
  const bytes = Buffer.alloc(8193);
  let length = 0;
  while (length < bytes.length) {
    const n = readSync(0, bytes, length, bytes.length - length, null);
    if (!n) break;
    length += n;
  }
  if (length === bytes.length) throw new Error();
  // Only the notice is probed. This small reader rejects duplicate object keys.
  const report = decode(bytes.subarray(0, length));
  if (!Object.hasOwn(report, 'operationOutcome') || Object.keys(report).length !== 1) throw new Error();
  process.stdout.write(requireCode(report.operationOutcome) + '\n');
} catch {
  process.exitCode = 1;
}
