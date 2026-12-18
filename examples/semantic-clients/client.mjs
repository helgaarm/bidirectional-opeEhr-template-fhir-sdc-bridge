import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const isDigest = value => typeof value === 'string' && /^[0-9a-f]{64}$/.test(value);

try {
  const paths = process.argv.slice(2);
  const cp = process.env.BRIDGE_CLASSPATH;
  if (!cp || paths.length < 4 || paths.length > 11) throw Error();
  const { stdout } = await promisify(execFile)('java', [
    '-Xmx256m', '-cp', cp, 'org.openehr.bridge.Main', 'semantic-discover', ...paths,
  ], { shell: false, encoding: 'utf8', timeout: 30_000, maxBuffer: 1_048_576 });

  const { schemaVersion, scope, status, discoveryId, candidates, clinicalApproval } = JSON.parse(stdout);
  if (schemaVersion !== '0.1.0' || scope !== 'review-only' || clinicalApproval !== false ||
      !['proposed', 'unresolved', 'ambiguous'].includes(status) || !isDigest(discoveryId) ||
      !Array.isArray(candidates)) throw Error();
  const ids = new Set();
  const questions = new Set();
  let eligible = 0;
  for (const candidate of candidates) {
    const { candidateId, questionId } = candidate;
    if (!isDigest(candidateId) || ids.has(candidateId) || !isDigest(questionId) ||
        typeof candidate.eligible !== 'boolean') throw Error();
    ids.add(candidateId);
    if (candidate.eligible) {
      eligible++;
      questions.add(questionId);
    }
  }
  console.log(JSON.stringify({ status, discoveryId, candidates: candidates.length, eligible,
    eligibleQuestions: questions.size, clinicalApproval }));
} catch {
  // Child errors can contain paths, payloads and diagnostics.
  console.error('Semantic discovery refused.');
  process.exitCode = 1;
}
