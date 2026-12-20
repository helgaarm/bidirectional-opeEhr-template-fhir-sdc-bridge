import { useMemo, useState, type ReactNode } from "react"
import {
  ArrowRight, Check, ChevronRight, CircleAlert, Copy, Download, FileCode2, FileJson,
  FileUp, FlaskConical, Info, LoaderCircle, Search, ShieldCheck, Upload,
} from "lucide-react"
import { download, example, readFile, run } from "./api"
import { advanced, detect, diagnostic, formats, releases, samples, today,
  type Document, type Format, type Release, type Settings, type Conversion } from "./workspace"
import { assets, display, type Asset } from "./files"

export function CopyButton({ text, name }: { text: string; name: string }) {
  const [state, set] = useState("")
  return <button className="icon" aria-label={"Copy " + name} title={state || "Copy " + name}
    onClick={async () => {
      try { await navigator.clipboard.writeText(text); set("Copied") }
      catch { set("Select the text to copy") }
      setTimeout(() => set(""), 1800)
    }}>
    {state === "Copied" ? <Check size={15} /> : state ? <CircleAlert size={15} /> : <Copy size={14} />}
  </button>
}

export function Library({ formats: enabled, open, busy, importFile, useMapping }: {
  formats: boolean; open: (key: string) => void; busy: boolean; importFile: () => void; useMapping: () => void
}) {
  const [filter, set] = useState("")
  const matches = samples.filter(s => [s.title, s.note, formats[s.format],
    s.format === "fhir" ? "FHIR" : "openEHR"].join(" ").toLowerCase().includes(filter.trim().toLowerCase()))
  return <div className="library">
    <div className="bar"><h1>Model library</h1>
      <div className="buttons">
        <button className="btn" disabled={busy} onClick={useMapping}>Use in mapping</button>
        <button className="btn primary" disabled={busy} onClick={importFile}><Upload />Import model</button>
      </div>
    </div>
    <p>Local repository of synthetic examples. Opening a model replaces the workspace and its unsaved edits.</p>
    <label className="search"><Search size={16} /><input type="search" aria-label="Search library"
      placeholder="Find an example…" value={filter} onChange={e => set(e.target.value)} /></label>
    <div className="samples">
      {matches.map(s => {
        const inactive = advanced(s.format) && !enabled
        return <button key={s.key} onClick={() => open(s.key)} disabled={busy || inactive} aria-label={"Open " + s.title}>
          <span><span className={"format " + s.format}>{s.format === "fhir" ? "FHIR " + releases[s.release || "4.0.1"]
            : "openEHR"} · {formats[s.format]}</span><ChevronRight size={17} /></span>
          <strong>{s.title}</strong><span>{s.note}</span>
          {inactive && <small>Start the server with --formats to use this reader.</small>}
        </button>
      })}
      {!matches.length && <p>No examples match your search.</p>}
    </div>
  </div>
}

function versionHint(source: string): Release | undefined {
  try {
    const profiles = JSON.parse(source).meta?.profile
    if (!Array.isArray(profiles)) return
    return (Object.keys(releases) as Release[]).find(version =>
      profiles.includes("http://hl7.org/fhir/StructureDefinition/Questionnaire|" + version))
  } catch { return }
}

export function ModelDialog({ initial, formatsEnabled, submit, failure, busy, mapping }: {
  initial?: Conversion; formatsEnabled: boolean; busy: boolean; failure: ReactNode; submit: (doc: Document) => void
  mapping?: boolean
}) {
  const [settings, set] = useState<Settings>({
    format: initial?.format || "wt", mode: initial?.mode || "extended", release: initial?.release || "4.0.1",
    date: initial?.date || today(), language: initial?.language || "",
  })
  const [file, select] = useState<{ name: string; raw: string }>()
  const [dependency, attach] = useState(initial?.dependency)
  const [issue, warn] = useState("")
  const [check, inspect] = useState("")
  const [working, wait] = useState(false)
  const [confirmed, confirm] = useState(!!initial)
  const { format, mode, date, release, language } = settings
  const native = advanced(format)
  const source = initial?.source || file?.raw
  const locked = busy || working
  const needsRelease = format === "fhir" && !confirmed
  function change(delta: Partial<Settings>) {
    set({ ...settings, ...delta })
    inspect("")
    warn("")
  }
  async function load(file?: File, adl = false) {
    if (adl) attach(undefined)
    else { select(undefined); attach(undefined) }
    warn("")
    inspect("")
    if (!file) return
    wait(true)
    try {
      const raw = await readFile(file, 1024 * 1024)
      if (adl) { attach(raw); return }
      const detected = detect(raw)
      const hint = detected === "fhir" ? versionHint(raw) : undefined
      select({ name: file.name, raw })
      confirm(!!hint)
      change({ format: detected || "wt", language: "", release: hint || "4.0.1" })
      if (!detected) warn("Format unknown. Select the source format to try its reader.")
    } catch (e) { warn(diagnostic(e)) }
    finally { wait(false) }
  }
  async function validate() {
    wait(true)
    warn("")
    inspect("")
    try {
      const reply = await run({ op: "inspect", format, source, release })
      const issues = JSON.parse(reply.result).issues
      inspect("Local reader accepted the model. " + (issues?.length || 0) + " issues. See the conversion report for details.")
    } catch (e) { warn(diagnostic(e)) }
    finally { wait(false) }
  }
  const refused = !source || locked || needsRelease || (native && (mapping ? format !== "opt14" : !formatsEnabled))
  return <form className="settings" onSubmit={e => {
    e.preventDefault()
    if (source && !refused) submit({ ...settings, source, key: initial?.key,
      expressionSource: initial?.expressionSource, dependency: format === "oet" ? dependency : undefined })
  }}>
    {!initial && <label className="upload">
      <FileUp size={25} />{file ? file.name : "Choose a synthetic model"}
      <input aria-label="Model file" type="file" disabled={locked} onChange={e => load(e.target.files?.[0])} />
      <small>UTF-8 · JSON up to 256 KiB · Native definitions up to 1 MiB</small>
    </label>}
    <div className="pair">
      <label>Source format<select disabled={!!initial || locked} value={format} onChange={e => {
        const f = e.target.value as Format
        confirm(false)
        change({ format: f, release: "4.0.1", language: "" })
      }}>{Object.entries(formats).map(([value, name]) =>
        <option value={value} key={value}>{name}</option>)}</select></label>
      <label>{format === "fhir" ? "Source FHIR release" : "Target FHIR release"}
        <select value={needsRelease ? "" : release} disabled={locked || format === "wt" || !!initial?.expressionSource}
          required onChange={e => { confirm(true); change({ release: e.target.value as Release }) }}>
          <option disabled value="">Select release</option>
          {Object.entries(releases).map(([id, name]) => <option value={id} key={id}>{name} · {id}</option>)}
        </select>
      </label>
    </div>
    {mapping ? <p>Inspect an existing Web Template, supported OPT XML or Questionnaire without generating a new counterpart.
      {native && format !== "opt14" && " This native format requires the separate Import model reader."}</p>
      : <p className="destination"><ArrowRight size={16} /> {format === "fhir" ? "Draft OPT XML v1 · Generic storage" : "FHIR Questionnaire · Structural projection"}</p>}
    {native && !formatsEnabled && !mapping && <p className="error">Native readers are disabled. Start the prepared server with --formats.</p>}
    {format === "oet" && <label>ADL 1.4 dependency {dependency && "(attached)"}
      <input type="file" disabled={locked} onChange={e => load(e.target.files?.[0], true)} /></label>}
    {!mapping && <><div className="pair">
      <label>Conversion mode<select disabled={locked} value={mode}
        onChange={e => change({ mode: e.target.value as Settings["mode"] })}>
        <option value="extended">Extended</option><option value="strict">Strict</option>
      </select></label>
      <label>Report date<input type="date" required disabled={locked} value={date}
        onChange={e => change({ date: e.target.value })} /></label>
    </div>
    <p>{mode === "strict" ? "Block output when the policy cannot carry the required meaning and constraints."
      : "Generate a review draft when possible. Check the report for lost constraints and omitted fields."}</p>
    {native && <label>Target language (existing translation)
      <input value={language} disabled={locked} pattern="[A-Za-z0-9\-]{0,64}" placeholder="Source language"
        onChange={e => change({ language: e.target.value })} /></label>}
    <p>Use synthetic inputs only. Conversion replaces this model’s answers and review session. Save drafts first.</p></>}
    {issue && <div className="error" role="alert">{issue}</div>}
    {check && <div className="success" role="status">{check}</div>}
    {failure}
    <div className="buttons">
      {!native && <button type="button" className="btn" onClick={validate} disabled={refused}><ShieldCheck />Check input</button>}
      <button className="btn primary" disabled={refused}>{locked && <LoaderCircle className="spin" />}
        {mapping ? "Add to mapping" : busy ? "Converting…" : "Convert"}</button>
    </div>
  </form>
}

export function Downloads({ files }: { files: Asset[] }) {
  return files.map(file => <button key={file.filename} onClick={() => download(file.filename, file.raw)}>
    {file.filename.endsWith(".json") ? <FileJson /> : <FileCode2 />}
    <span>{file.title}<small>{file.filename}</small></span><Download size={16} />
  </button>)
}

export function Files({ w, response, enabled }: { w: Conversion; response: string | null; enabled: boolean }) {
  const [busy, wait] = useState("")
  const [error, warn] = useState("")
  const [draft, setDraft] = useState("")
  async function create(action: "example" | "candidate") {
    wait(action)
    warn("")
    try {
      if (action === "example") download("example-response.json", await example("measures-data"))
      else {
        const reply = await run({ op: "archetype", source: w.source, result: w.result })
        if (!reply.target) throw new Error("DRAFT_REFUSED")
        setDraft(reply.target)
      }
    } catch (e) { warn(diagnostic(e)) }
    finally { wait("") }
  }
  return <div className="exports">
    <p>{w.target ? "Draft output for review only. Keep the complete result with the original source."
      : "Conversion blocked. No converted target is available."}</p>
    {response && <p>The preview response is an in-progress synthetic draft for FHIR {w.release}. It may omit required answers.</p>}
    <Downloads files={assets(w, response)} />
    {w.key === "measures" && w.release === "4.0.1" && <button disabled={!!busy} onClick={() => create("example")}>
      <FileJson /><span>Synthetic example response<small>Completed R4 fixture with its own subject, date and answers</small></span><Download size={16} />
    </button>}
    {w.format === "fhir" && w.release === "4.0.1" && w.target &&
      (draft ? <button onClick={() => download("candidate.adls", draft)}>
        <FileCode2 /><span>Download candidate archetype<small>ADL 2 · Unmanaged EVALUATION draft</small></span><Download size={16} />
      </button> : <button disabled={!enabled || !!busy} onClick={() => create("candidate")}>
        <FileCode2 /><span>Generate candidate archetype
          <small>{enabled ? "ADL 2 · Replay and check with Archie" : "Requires native readers (--formats)"}</small></span>
        {busy === "candidate" ? <LoaderCircle className="spin" size={16} /> : <ChevronRight size={16} />}
      </button>)}
    {error && <div className="error" role="alert">{error}</div>}
  </div>
}

export function SourceView({ w }: { w: Conversion }) {
  const files = useMemo(() => assets(w), [w])
  return <CompareFiles files={files} initial={w.target ? 1 : 2} />
}

export function CompareFiles({ files, initial = 1 }: { files: Asset[]; initial?: number }) {
  const [current, set] = useState(initial)
  if (files.length < 2) return <p>Add two models to compare source documents.</p>
  const index = files[current] ? current : 1
  return <div className="sources">{[files[0], files[index]].map((file, i) => <article key={i}>
    <div className="bar">
      {i ? <select aria-label="Compare with source" value={index} onChange={e => set(+e.target.value)}>
        {files.slice(1).map((v, n) => <option key={v.filename} value={n+1}>{v.title}</option>)}
      </select> : <strong>{file.title}</strong>}
      <CopyButton text={file.raw} name={file.title} />
      <button className="icon" aria-label={"Download " + file.title}
        onClick={() => download(file.filename, file.raw)}><Download size={16} /></button>
    </div>
    <pre tabIndex={0}>{file.filename.endsWith(".json") ? display(file.raw) : file.raw}</pre>
  </article>)}</div>
}

export function Report({ w, configure }: { w: Conversion; configure?: () => void }) {
  const [filter, set] = useState("")
  const { coverage, status, losses, mappingPolicy } = w.report
  const names = new Map(w.rows.map(row => [row.id, row.label]))
  const results = losses.filter(l => [l.code, l.pointer, l.property, names.get(l.sourceId)]
    .join(" ").toLowerCase().includes(filter.trim().toLowerCase()))
  return <section className="report">
    <div className="bar"><h2>{status === "blocked" ? "Conversion blocked" : "Draft for review"}</h2>
      {configure && <button className="btn" onClick={configure}>Configure</button>}
      <button className="btn primary" onClick={() => download("report.md", w.explanation)}><Download />Readable report</button>
    </div>
    <p>{w.date} · {w.report.engineVersion} · {w.mode} · {mappingPolicy.id} v{mappingPolicy.version}</p>
    <div className="metrics">
      <div>Structure<strong>{coverage.structural.projected} of {coverage.structural.total} projected</strong></div>
      <div>Clinical meaning<strong>{coverage.semantic.status.replaceAll("-", " ")}</strong></div>
      <div>Independent validation<strong>Not run here</strong></div>
    </div>
    {!!w.report.reviewRequired?.length && <p>Review required for {w.report.reviewRequired.join(", ")}</p>}
    <details><summary>Trace and source identifiers</summary>
      <pre>{JSON.stringify({ conversion: w.report.id, source: w.report.source, target: w.report.target,
        targetSha256: w.targetHash, mappingPolicy }, null, 2)}</pre>
    </details>
    <div className="bar"><h3>Information loss ({results.length})</h3>
      <label className="search"><Search size={16} /><input type="search" placeholder="Filter findings…"
        aria-label="Filter findings" value={filter} onChange={e => set(e.target.value)} /></label></div>
    {results.map((loss, i) => <div className="finding" key={i}>
      <strong>{names.get(loss.sourceId) || "Document"}</strong><code>{loss.code}</code>
      <span>{loss.required ? "Required" : "Optional"} · {loss.property}</span>
      <code>{loss.document} {loss.pointer || "/"}</code>
    </div>)}
    {results.length === 0 && <p>No matching findings.</p>}
  </section>
}

declare const __WORKBENCH_NOTICES__: string
export function Help({ formats, startDemo }: { formats: boolean; startDemo: () => void }) {
  return <div className="guide">
    <p><Info size={16} /> Use synthetic inputs only. This local tool has no clinical write path.</p>
    <h3>Try a mapping with test data</h3>
    <p>A mapping connects an openEHR template and a FHIR Questionnaire. A trial converts a COMPOSITION
      to a QuestionnaireResponse (TP → QR) or runs the reverse route (QR → TP).</p>
    <button className="btn primary" onClick={startDemo}><FlaskConical />Start mapping demo</button>
    <ol>
      <li>Choose <strong>Measurement notes</strong> in Mapping set. Select a direction under <strong>Active route</strong>.</li>
      <li>Open <strong>Report</strong>. Choose <strong>Check plan</strong>, then <strong>Load test inputs</strong> and <strong>Run trial</strong>.</li>
      <li>Compare the records in <strong>Source &amp; target</strong>. In <strong>Round trip</strong>, choose <strong>Run instance round trip</strong> to
        check the return route using the first output and the supplied context.</li>
    </ol>
    <h3>Register and save routes</h3>
    <p>To work with your own definitions, choose <strong>Mapping set → Start empty</strong> and add the models.
      Register one direction or choose <strong>Both</strong> for two separate routes.
      Each route needs a supported implementation before it can run.</p>
    <p>Choose <strong>Export → Mapping package</strong> before switching or reloading.
      Resume with <strong>Mapping set → Open a saved package</strong>. Answers, execution context and trial results
      stay separate. The browser saves no session.</p>
    <h3>Inspect a model conversion</h3>
    <p>Choose a model in the library or import a Questionnaire or Web Template. Confirm the FHIR release.
      Native readers are {formats ? "enabled" : "off. Restart with --formats after preparing the additional readers"}.</p>
    <p>Select a row to compare paths, constraints and findings. Try synthetic answers in Form preview.
      The Packet request example runs the local SDC expression subset. Round trip compares model definitions here.</p>
    <p>Semantic review accepts local R4 definitions and a locked catalogue with an optional ConceptMap.
      Clinical review and independent standards validation remain separate.</p>
    <button className="btn" onClick={() => download("third-party-notices.txt", __WORKBENCH_NOTICES__)}>
      <Download size={16} />Third-party notices
    </button>
  </div>
}
