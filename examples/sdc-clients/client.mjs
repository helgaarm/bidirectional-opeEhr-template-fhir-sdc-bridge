import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promisify } from 'node:util';

try {
  const [operation, path, ...extra] = process.argv.slice(2);
  const cp = process.env.BRIDGE_CLASSPATH;
  if (!cp || !path || extra.length || !['populate', 'observations'].includes(operation)) throw Error();
  const { stdout } = await promisify(execFile)('java', [
    '-Xmx256m', '-cp', cp, 'org.openehr.bridge.Main', 'sdc', operation, path, '2026-12-18',
  ], { shell: false, encoding: 'utf8', timeout: 30_000, maxBuffer: 1_048_576 });

  // A JS number alone would lose the scale in 171.20. Retain the original decimal token.
  const { report, resource, trace } = JSON.parse(stdout, (_, value, context) =>
    typeof value === 'number' && context.source.includes('.') ? JSON.rawJSON(context.source) : value);
  const { status, sdcVersion, sourceSha256 } = report;
  const target = operation === 'populate' ? 'QuestionnaireResponse' : 'Bundle';
  const targetSha256 = createHash('sha256').update(JSON.stringify(resource)).digest('hex');
  if (status !== 'review' || report.mode !== 'synthetic-only' || report.persisted !== false ||
      report.clinicalApproval !== false || report.operation !== operation || resource.resourceType !== target ||
      !['3.0.0', '4.0.0'].includes(sdcVersion) || !Array.isArray(trace) || trace.length !== report.traceEntries ||
      typeof sourceSha256 !== 'string' || !/^[0-9a-f]{64}$/.test(sourceSha256) ||
      targetSha256 !== report.targetSha256) throw Error();
  const summary = { status, operation, sdcVersion, target, traceEntries: trace.length, sourceSha256, targetSha256 };
  if (operation === 'populate') {
    const code = report.operationOutcome.issue[0].details.coding[0].code;
    if (code !== 'BRIDGE_CONVERSION_REVIEW') throw Error();
    summary.conversionWarningCode = code;
  }
  console.log(JSON.stringify(summary));
} catch {
  // Child errors may contain the full command, request path or result.
  console.error('SDC request refused.');
  process.exitCode = 1;
}
