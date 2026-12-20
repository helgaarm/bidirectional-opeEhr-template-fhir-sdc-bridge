import { useState, type ReactNode } from "react"
import { ArrowRight, Download, FileUp, FlaskConical, Network, Plus, Trash2 } from "lucide-react"
import { download, example, readFile } from "../api"
import { ConversionNotice } from "../ConversionNotice"
import { CompareFiles, Downloads, Report } from "../panels"
import { QuestionnairePreview } from "../preview/QuestionnairePreview"
import { convert, diagnostic, sample, samples, today, type Conversion } from "../workspace"
import { BindingEditor } from "./BindingEditor"
import { TrialPanel } from "./TrialPanel"
import {
  activeFiles, addModel, capability, content, directions, edit, empty, files, generatedPair, inspect, packageLimit,
  partialScope, register, removeModel, removeRoute,
  request, selectRoute, type Direction, type MappingSet, type ModelInfo, type Trial,
} from "./model"
import "./routes.css"

type Change = { change: (work: () => Promise<MappingSet>) => void; busy: boolean }
type Props = Change & {
  set: MappingSet; tab: string; update: (next: MappingSet) => void
  review: () => void; report: () => void; onTrial: (value?: Trial) => void
  response: string | null; onResponse: (value: string | null) => void
}

export function MappingChoice({ conversion, current, busy, change, failure }: Change & {
  conversion?: Conversion; current?: MappingSet; failure: ReactNode
}) {
  const [title, setTitle] = useState("New mapping set")
  return <div className="settings">
    <p>Register models and directions here. Use synthetic files only. Export your work before switching sets.</p>
    {current && <button className="btn" onClick={() => download("mapping-package.json", current.raw)}>
      <Download />Save current set</button>}
    <h3>Choose a synthetic example</h3>
    <div className="ms-examples">
      {[
        ["measurements", "Measurement notes", "Compare two readings. Check that 171.20 cm keeps its precision and zero steps stays distinct from a missing count."],
        ["medicines", "Medicines", "Keep a note with the first of two medicines and preserve a false answer to the follow-up question."],
        ["batch", "Batch", "Run both examples for one event. Inspect two separate outputs in one verified package."],
      ].map(([key, label, description]) =>
        <button className="btn" key={key} disabled={busy} aria-label={label} aria-describedby={"demo-" + key}
          onClick={() => change(async () => inspect(await example("mapping-" + key)))}>
          <span>{label}<small id={"demo-" + key}>{description}</small></span><ArrowRight />
        </button>)}
    </div>
    <label className="upload"><FileUp />Open a saved package
      <input type="file" aria-label="Mapping package" accept=".json,application/json" disabled={busy}
        onChange={e => {
          const file = e.target.files?.[0]
          e.target.value = ""
          if (file) change(async () => inspect(await readFile(file, packageLimit)))
        }} />
      <small>UTF-8 JSON · up to 6 MiB including transport overhead</small>
    </label>
    <label>New set title<input value={title} maxLength={512} onChange={e => setTitle(e.target.value)} /></label>
    <div className="buttons ms-presets">
      {conversion?.target && (["wt", "opt14"].includes(conversion.format) ||
        conversion.format === "fhir" && conversion.release === "4.0.1") &&
        <button className="btn" disabled={busy || !title.trim()}
          onClick={() => change(() => generatedPair(title.trim(), conversion))}>Use generated pair</button>}
      {conversion && ["wt", "fhir", "opt14"].includes(conversion.format) &&
        <button className="btn" disabled={busy || !title.trim()} onClick={() =>
          change(async () => addModel(await empty(title.trim()), conversion))}>Use current model</button>}
      <button className="btn primary" disabled={busy || !title.trim()} onClick={() =>
        change(() => empty(title.trim()))}><Plus />Start empty</button>
    </div>
    {failure}
  </div>
}

export function MappingExports({ set, response }: { set: MappingSet; response: string | null }) {
  const exports = files(set)
  if (response) exports.push({ title: "In-progress preview response", filename: "draft-response.json", raw: response })
  return <div className="exports">
    <p>Only the mapping package restores your work. It contains definitions and references. Synthetic answers,
      trial results and context files stay separate. All downloads are for private review.</p>
    <Downloads files={exports} />
  </div>
}

function Observe() {
  const [observed, show] = useState<ModelInfo>()
  const [error, warn] = useState("")
  const [busy, wait] = useState(false)
  async function observe(file?: File) {
    show(undefined)
    warn("")
    if (!file) return
    wait(true)
    try {
      const { data } = await request("mapping-observe", await readFile(file))
      const model = data.models?.[0]
      if (!model || data.report.status !== "review") throw new Error(data.report.blockers[0] || "INVALID_REPLY")
      show(model)
    } catch (e) { warn(diagnostic(e)) }
    finally { wait(false) }
  }
  return <details>
    <summary>Only have a report?</summary>
    <p>Inspect a synthetic COMPOSITION without storing it. Observed occurrences cannot establish required values,
      defaults or allowed answers. Add an actual template before registration.</p>
    <label>Inspect report<input type="file" aria-label="Inspect report" disabled={busy}
      onChange={e => observe(e.target.files?.[0])} /></label>
    {error && <div role="alert" className="error">{error}</div>}
    {observed && <>
      <strong>Unresolved model · instance-observed · {observed.nodes.length} occurrences</strong>
      <div className="ms-list">{observed.nodes.map((n, i) =>
        <div key={i}><strong>{n.type}</strong> <code>{n.sourceLocator}</code></div>)}</div>
    </>}
  </details>
}

function Registration({ set, busy, change, report }: Pick<Props, "set" | "busy" | "change" | "report">) {
  const { models, routes } = set.revision
  const [selected, select] = useState(models.map(m => m.alias))
  const [direction, choose] = useState<Direction | "both">("forward")
  const [library, pick] = useState("vitals")
  const [mode, conversionMode] = useState<"strict" | "extended">("extended")
  const [date, onDate] = useState(today)
  const aliases = (kind: string) => models.filter(m => selected.includes(m.alias) && m.kind === kind).map(m => m.alias)
  const templates = aliases("template"), forms = aliases("questionnaire")
  const template = templates.length === 1 ? models.find(m => m.alias === templates[0] && m.format === "wt") : undefined
  async function generate() {
    if (!template) throw new Error("MAPPING_FORMAT_UNSUPPORTED")
    const generation = await convert({ format: "wt", mode, date, release: "4.0.1",
      source: content(set.pkg, template.documentRef.id) })
    if (!generation.target) return { ...set, trial: undefined, generation }
    const next = await addModel(set, { format: "fhir", mode, date, release: "4.0.1", source: generation.target }, true)
    return { ...next, generation }
  }
  const hasUnbound = models.some(m => !routes.some(r => [...r.sourceAliases, ...r.targetAliases].includes(m.alias)))
  return <details className="report ms-register" open={!routes.length || hasUnbound}>
    <summary>Models and registration · {templates.length} templates · {forms.length} Questionnaires</summary>
    <div className="settings">
      <p>Choose the models to use together. Add an existing definition with Add model, select a library example
        or generate an R4 draft from one Web Template. New routes start without executable rules.</p>
      <div className="ms-line">
        <label>Library model<select value={library} onChange={e => pick(e.target.value)}>
          {samples.filter(s => (s.format === "fhir" || s.format === "wt") && s.key !== "expressions").map(s =>
            <option value={s.key} key={s.key}>{s.title}</option>)}
        </select></label>
        <button className="btn" disabled={busy} onClick={() => change(async () => addModel(set, await sample(library)))}>
          <Plus />Add from library</button>
      </div>
      <div className="ms-models">
        {(["template", "questionnaire"] as const).map(kind => <section className="ms-group" key={kind}>
          <h3>{kind === "template" ? "openEHR templates" : "FHIR Questionnaires"}</h3>
          {models.filter(m => m.kind === kind).map(m => {
            const info = set.inspection.data.models?.find(i => i.alias === m.alias)
            const used = routes.some(r => [...r.sourceAliases, ...r.targetAliases].includes(m.alias)) ||
              m.kind === "questionnaire" && models.some(t => t.format === "opt" && t.neutralModelRef &&
                JSON.parse(content(set.pkg, t.neutralModelRef.id)).report.source.sha256 === m.documentRef.sha256)
            return <div className="ms-option" key={m.alias}>
              <label><input type="checkbox" checked={selected.includes(m.alias)} onChange={e => select(e.target.checked
                ? [...selected, m.alias] : selected.filter(id => id !== m.alias))} />
                <span>{m.alias} · {info?.identity || m.canonical || m.identity || "Local draft"}
                  <small>{m.format} {m.formatVersion} · {info?.state} · {m.derivation}</small>
                </span>
              </label>
              {!used && <button disabled={busy} className="icon" aria-label={"Remove " + m.alias}
                onClick={() => change(() => removeModel(set, m))}><Trash2 size={15} /></button>}
            </div>
          })}
          {!models.some(m => m.kind === kind) && <p>No {kind} selected.</p>}
        </section>)}
      </div>
      {template && <div className="ms-line">
        <label>Generation policy<select value={mode} onChange={e => conversionMode(e.target.value as typeof mode)}>
          <option value="extended">Extended</option><option value="strict">Strict</option>
        </select></label>
        <label>Generation date<input type="date" value={date} onChange={e => onDate(e.target.value)} /></label>
        <button className="btn" disabled={busy || !date} onClick={() => change(generate)}>Generate Questionnaire</button>
      </div>}
      {set.generation && <div className={set.generation.target ? "success" : "error"}>
        {set.generation.target ? "Local draft generated. No publisher identity or SDC conformance asserted." : "Generation blocked."}
        {" "}<button onClick={report}>Review {set.generation.report.losses.length} findings →</button>
      </div>}
      <div className="ms-line">
        <label>Registration<select value={direction} onChange={e => choose(e.target.value as typeof direction)}>
          <option value="forward">TP → QR · Forward</option><option value="reverse">QR → TP · Reverse</option>
          <option value="both">Both · Two separate routes</option>
        </select></label>
        <button className="btn primary" disabled={busy || !templates.length || !forms.length}
          onClick={() => change(async () => {
            const next = register(set.revision, templates, forms, direction)
            return edit(set, { routes: next }, undefined, next[routes.length].id)
          })}><Network />Register routes</button>
      </div>
      <Observe />
    </div>
  </details>
}

function Summary({ set, busy, change, update }: Props) {
  const { route, revision, pkg } = set
  const frozen = pkg.editingState === "frozen"
  const active = route && set.inspection.data.routes?.find(r => r.routeId === route.id)?.assessment
  const paired = revision.routes.find(r => r.id === route?.pairedRouteId)
  const scoped = revision.models.filter(m => !route || [...route.sourceAliases, ...route.targetAliases].includes(m.alias))
  return <section className="ms-summary settings" aria-label="Mapping revision">
    <div className="ms-line">
      {route && <label>Active route<select value={route.id} disabled={busy}
        onChange={e => update(selectRoute(set, revision.routes.find(r => r.id === e.target.value)))}>
        {revision.routes.map(r => <option key={r.id} value={r.id}>
          {directions[r.direction]} · {r.sourceAliases.join(", ")} → {r.targetAliases.join(", ")} · {r.id}
        </option>)}
      </select></label>}
      {(["template", "questionnaire"] as const).map(kind => {
        const choices = scoped.filter(m => m.kind === kind)
        if (choices.length < 2) return null
        const name = kind === "template" ? "template" : "form"
        return <label key={kind}>Active {kind}<select value={set[name]?.alias} disabled={busy} onChange={e =>
          update({ ...set, [name]: choices.find(m => m.alias === e.target.value), trial: undefined })}>
          {choices.map(m => <option key={m.alias}>{m.alias}</option>)}</select></label>
      })}
      <div className="ms-lock">
        <strong>{revision.requestedDirections.length === 2 ? "Both directions" :
          revision.requestedDirections[0] || "No routes"} · {pkg.editingState}</strong>
        <code title={pkg.revisionRef.sha256}>{pkg.revisionRef.sha256.slice(0, 16)}…</code>
      </div>
      <div className="spacer" />
      {route && !frozen && <button className="btn" disabled={busy} onClick={() =>
        change(() => edit(set, { routes: removeRoute(revision, route.id) }))}>Remove route</button>}
      <button className="btn" disabled={busy || (!frozen && !revision.routes.length)}
        onClick={() => change(() => edit(set, {}, undefined, route?.id, !frozen))}>
        {frozen ? "New revision" : "Freeze revision"}</button>
    </div>
    {pkg.evidenceRefs.length > 0 && <p>Export this package before editing. Evidence stays with the original revision.</p>}
    {active && <p>{route!.direction === "forward" ? "COMPOSITION to QuestionnaireResponse" : "QuestionnaireResponse to COMPOSITION"}
      {paired && partialScope(route!, paired) && " · Partial two-way field coverage"}
      {" · "}{capability(set)} · {active.executionStatus === "ready" ? "Synthetic adapter available" : "Execution " + active.executionStatus}
      {" · "}{active.coverage.selected} selected · {active.coverage.proposed} proposed · {active.coverage.excluded} excluded
      {" · "}{active.coverage.uncovered} uncovered · Review unverified
      {" · "}Return test {set.trial?.data.comparison?.status || "not run"}
    </p>}
  </section>
}

export function MappingViews(props: Props) {
  const { set, tab, busy, change, report, review, onTrial, response, onResponse } = props
  const { source, release, template } = activeFiles(set)
  const assets = files(set)
  const eligible = template && source && release === "4.0.1"
  const split = assets.length - set.revision.models.length
  const models = assets.slice(split)
  const evidence = assets.slice(1, split)
  const compare = set.trial?.assets.length
    ? [...set.trial.inputs.slice(0, 1), ...set.trial.assets, ...set.trial.inputs.slice(1), ...models,
      ...evidence.filter(a => !set.trial?.assets.includes(a))]
    : [...models, ...evidence]
  return <div className="page model ms-root">
    <ConversionNotice />
    <Summary {...props} />
    <div hidden={tab !== "Mapping"} className="ms-stack">
      {set.pkg.editingState === "draft" && <Registration {...{ set, busy, change, report }} />}
      {set.route && <>
        <div className="bar">
          <h2>Field bindings · {set.route.assembly.mode}</h2>
          <div className="buttons">
            <button className="btn" disabled={!eligible || busy} title={!eligible ? "Requires WT 2.3 and R4" : ""}
              onClick={review}><Network />Review connections</button>
            <button className="btn primary" disabled={busy} onClick={report}><FlaskConical />Plan and test<ArrowRight /></button>
          </div>
        </div>
        {!eligible && <p>Semantic review requires a Web Template 2.3 and a Questionnaire R4 4.0.1.</p>}
        <BindingEditor {...{ set, busy, change }} route={set.route} />
      </>}
    </div>
    {source && release && <div hidden={tab !== "Form preview"}>
      <QuestionnairePreview questionnaire={JSON.parse(source.replace(/^\uFEFF/, ""))} release={release}
        date={today()} onResponse={onResponse} />
    </div>}
    {tab === "Source & target" && <CompareFiles files={compare} />}
    <div hidden={tab !== "Report" && tab !== "Round trip"} className="ms-stack">
      {set.route ? <TrialPanel set={set} route={set.route} roundtrip={tab === "Round trip"}
        onTrial={onTrial} response={response} /> : <p>Register a route to check the plan and run a synthetic trial.</p>}
      <section className="report">
        <h2>Model inspection</h2>
        <p>{set.revision.id} · {set.revision.version} · {set.revision.models.length} models
          {" · "}{set.pkg.evidenceRefs.length} evidence references. Independent validation and review must be verified separately.</p>
        <details><summary>Revision and model locks</summary><pre>{JSON.stringify(set.revision, null, 2)}</pre></details>
        <details><summary>Inspection and coverage by direction</summary><pre>{set.inspection.raw}</pre></details>
      </section>
      {set.generation && <Report w={set.generation} />}
    </div>
  </div>
}
