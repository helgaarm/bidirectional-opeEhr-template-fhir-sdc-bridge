import { defineConfig } from "vite"
import { readFileSync } from "node:fs"
import { resolve } from "node:path"

// The loopback build must carry the installed licence texts, including Lucide's
// separate attribution for Feather icons and both unmodified font licences.
function notices() {
  const read = (path: string) => readFileSync(resolve(import.meta.dirname, path), "utf8")
  const lock = JSON.parse(read("package-lock.json"))
  const text = []
  for (const name of Object.keys(lock.packages).filter(Boolean).sort()) {
    const pkg = lock.packages[name]
    if (pkg.dev) continue
    if (!/^node_modules\/(?:@[\w-]+\/)?[\w-]+$/.test(name) || !["MIT", "ISC", "OFL-1.1"].includes(pkg.license)) {
      throw new Error("Review the runtime dependency and its licence before bundling")
    }
    const installed = JSON.parse(read(name + "/package.json"))
    if (installed.version !== pkg.version || installed.license !== pkg.license) throw new Error("Stale installation")
    text.push(installed.name + " " + pkg.version + " · " + pkg.license + "\n" + read(name + "/LICENSE"))
  }
  return text.join("\n\n")
}

export default defineConfig({
  define: { __WORKBENCH_NOTICES__: JSON.stringify(notices()) },
  build: { assetsInlineLimit: 0, target: "es2022" },
})
