import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promisify } from 'node:util';

const run = promisify(execFile);

// The Java CLI checks the local file and writes one bounded JSON result to stdout.
async function convert(argv) {
  const versioned = argv.length === 4 && argv[0] === 'reverse-fhir';
  const reverse = versioned || (argv.length === 3 && argv[0] === 'reverse');
  if (!reverse && argv.length !== 1) throw new Error();
  const path = reverse ? argv.at(-2) : argv[0];
  const mode = reverse ? argv.at(-1) : 'extended';
  const classpath = process.env.BRIDGE_CLASSPATH;
  if (!classpath || !path) throw new Error();
  const args = [
    '-Xmx256m', '-cp', classpath, 'org.openehr.bridge.Main',
    ...(reverse ? argv : ['convert', path, mode]), '2026-12-18',
  ];
  const { stdout } = await run('java', args, {
    shell: false, encoding: 'utf8', timeout: 30_000, maxBuffer: 1_048_576,
  });
  const { report, opt, canonical } = JSON.parse(stdout);
  const conversionWarningCode = report.operationOutcome.issue[0].details.coding[0].code;
  if (mode !== 'extended' || report.status !== 'review' ||
      conversionWarningCode !== 'BRIDGE_CONVERSION_REVIEW') throw new Error();
  if (versioned && (report.source.version !== argv[1] || canonical.sources[0].version !== argv[1])) throw new Error();
  if (reverse && (opt.status !== 'draft' ||
      createHash('sha256').update(opt.xml, 'utf8').digest('hex') !== opt.sha256)) throw new Error();
  const { projected, total } = report.coverage.structural;
  return {
    status: report.status, projected, total,
    sourceSha256: report.source.sha256, targetSha256: reverse ? opt.sha256 : report.target.sha256,
    conversionWarningCode,
    ...(versioned ? { fhirVersion: report.source.version } : {}),
  };
}

try {
  console.log(JSON.stringify(await convert(process.argv.slice(2))));
} catch {
  // Neither parser diagnostics nor the private result belong in an application log.
  console.error('No draft available for review.');
  process.exitCode = 1;
}
