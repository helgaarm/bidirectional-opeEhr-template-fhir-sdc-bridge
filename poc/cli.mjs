import { readInput, check, Refusal } from './input.mjs';
import { convert } from './bridge.mjs';
import { answer, project } from './response.mjs';

try {
  const [file, ...args] = process.argv.slice(2);
  const preview = args[0] === '--preview';
  if (preview) args.shift();
  const [action, values] = args;
  check(file && (args.length === 0 ||
    (args.length === 2 && ['--project', '--answers'].includes(action))), 'arguments');
  const result = convert(readInput(file), preview);
  if (result.status === 'rejected') process.exitCode = 2;
  else if (action) {
    const input = readInput(values).value;
    const response = action === '--answers' ? answer(result, input) : input;
    result.projection = project(result, response);
    if (action === '--answers') result.response = response;
  }
  process.stdout.write(JSON.stringify(result, null, 2) + '\n');
} catch (err) {
  // Never echo an input, an OS error containing a path, or JSON parser context.
  console.error('Refused input (' + (err instanceof Refusal ? err.message : 'read-or-parse') + ')');
  process.exitCode = 2;
}
