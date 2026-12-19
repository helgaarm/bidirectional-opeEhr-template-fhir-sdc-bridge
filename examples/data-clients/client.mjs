import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promisify } from 'node:util';

async function convert(args) {
  const [from, mapping, questionnaire, model, context, source] = args;
  const cp = process.env.BRIDGE_CLASSPATH;
  if (!cp || args.length !== 6 || !['response', 'composition'].includes(from)) throw new Error();
  const { stdout } = await promisify(execFile)('java', [
    '-Xmx256m', '-cp', cp, 'org.openehr.bridge.Main', 'clinical-data',
    from, mapping, questionnaire, model, context, '2026-12-18', source,
  ], { shell: false, timeout: 30_000, maxBuffer: 1_048_576, encoding: 'utf8' });

  // Preserve the lexical scale of quantities such as 171.20 when hashing the compact resource.
  const { report, resource } = JSON.parse(stdout, (_, value, token) =>
    typeof value === 'number' && token.source.includes('.') ? JSON.rawJSON(token.source) : value);
  const targetSha256 = createHash('sha256').update(JSON.stringify(resource), 'utf8').digest('hex');
  const sourceSha256 = report.source.sha256;
  const conversionWarningCode = report.operationOutcome.issue[0].details.coding[0].code;
  const { answers, groups, missingOptional } = report.coverage;
  if (report.status !== 'review' || report.mode !== 'synthetic-only' || report.clinicalApproval !== false ||
      conversionWarningCode !== 'BRIDGE_CONVERSION_REVIEW' ||
      report.validation.answerReadback !== 'matched' || report.source.format !== from ||
      typeof sourceSha256 !== 'string' || !/^[0-9a-f]{64}$/.test(sourceSha256) ||
      targetSha256 !== report.target.sha256 ||
      ![answers, groups, missingOptional].every(n => Number.isSafeInteger(n) && n >= 0)) throw new Error();
  return { status: 'review', from, answers, groups, missingOptional, sourceSha256, targetSha256, conversionWarningCode };
}

try {
  console.log(JSON.stringify(await convert(process.argv.slice(2))));
} catch {
  // Child process errors may include command arguments and the full result.
  console.error('Data conversion refused.');
  process.exitCode = 1;
}
