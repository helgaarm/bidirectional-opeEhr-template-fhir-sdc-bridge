import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const run = promisify(execFile);

// The Java CLI checks the local file and writes one bounded JSON result to stdout.
async function convert(path) {
  const classpath = process.env.BRIDGE_CLASSPATH;
  if (!classpath || !path) throw new Error();
  const args = [
    '-Xmx256m', '-cp', classpath, 'org.openehr.bridge.Main',
    'convert', path, 'extended', '2026-12-18',
  ];
  const { stdout } = await run('java', args, {
    shell: false, encoding: 'utf8', timeout: 30_000, maxBuffer: 1_048_576,
  });
  const { report } = JSON.parse(stdout);
  if (report.status !== 'review') throw new Error();
  const { projected, total } = report.coverage.structural;
  return {
    status: report.status, projected, total,
    sourceSha256: report.source.sha256, targetSha256: report.target.sha256,
  };
}

try {
  if (process.argv.length !== 3) throw new Error();
  console.log(JSON.stringify(await convert(process.argv[2])));
} catch {
  // Neither parser diagnostics nor the private result belong in an application log.
  console.error('No draft available for review.');
  process.exitCode = 1;
}
