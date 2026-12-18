import { spawnSync } from "node:child_process"
import { resolve } from "node:path"

// Keep paths out of shell strings. Never echo a rejected input, child stderr or the answer.
const paths = process.argv.slice(2).map(p => resolve(p))
if (paths.length === 2) {
  const result = spawnSync("python3", ["-IB", "scripts/helsenorge.py", "response", paths[0],
    "--response", paths[1], "--mode", "extended", "--release", "4.0.1", "--date", "2026-12-18"],
    { timeout: 100_000, maxBuffer: 1_048_576 })
  if (result.status === 0) {
    // Do not reserialize the report. Exact bytes matter for replay.
    process.stdout.write(result.stdout)
  } else process.exitCode = 1
} else process.exitCode = 1
if (process.exitCode) console.error("Pair refused.")
