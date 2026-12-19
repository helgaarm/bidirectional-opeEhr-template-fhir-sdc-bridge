import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react"
import {
  Braces, ClipboardList, FileSearch, GitCompareArrows, Languages, Layers, ListChecks,
  LoaderCircle, MessagesSquare, PackageOpen, RefreshCw,
} from "lucide-react"
import { QuestionnairePreview } from "../preview/QuestionnairePreview"
import { ConversionNotice } from "../ConversionNotice"
import { diagnostic } from "../workspace"
import { Files, Findings, Save, Status } from "./Findings"
import { languages, release, review, type Language, type Mode, type Request, type Review } from "./review"
import "./panel.css"

type Props = { source?: string; release?: string; mode?: Mode; date: string }
const workflows = [
  ["Web Template", Layers], ["Questionnaire", ClipboardList], ["Authoring", GitCompareArrows], ["Task / Bundle", PackageOpen],
] as const
type Workflow = typeof workflows[number][0]

// Display strings only. The answer values and reviewed form bytes stay unchanged.
const prompts = {
  nb: { lang: "nb", yes: "Ja", no: "Nei", unset: "Ikke besvart", choose: "Velg et alternativ",
    required: "Obligatorisk felt", safety: "Bruk bare syntetiske svar. Ikke oppgi pasientopplysninger." },
  nn: { lang: "nn", yes: "Ja", no: "Nei", unset: "Ikkje svart", choose: "Vel eit alternativ",
    required: "Obligatorisk felt", safety: "Bruk berre syntetiske svar. Ikkje oppgi pasientopplysningar." },
}

function Check({ request, children }: { request: Request; children: (result: Review) => ReactNode }) {
  const [state, setState] = useState<{ request: Request; value?: Review; error?: string }>()
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    let current = true
    review(request, () => current).then(
      value => { if (current && value) setState({ request, value }) },
      failure => {
        if (!current) return
        const limit = request.action === "task" ? "1 MiB" : "256 KiB"
        const code = failure instanceof Error && failure.message
        const error = code === "INPUT_LIMIT" ? `Choose a non-empty JSON file up to ${limit}. (INPUT_LIMIT)`
          : code === "INVALID_REPLY" ? "The local report could not be verified. (INVALID_REPLY)" : diagnostic(failure)
        setState({ request, error })
      },
    )
    return () => { current = false }
  }, [request, retry])
  // Invalidate the previous report and its preview before the new request runs.
  if (state?.request !== request) return <p className="hn-card hn-loading" role="status">
    <LoaderCircle className="spin" size={18} aria-hidden />Checking locally…
  </p>
  if (state.value) return children(state.value)
  return <div className="bar error" role="alert">{state.error}
    <button className="btn" onClick={() => { setState(undefined); setRetry(retry + 1) }}>
      <RefreshCw aria-hidden />Retry
    </button>
  </div>
}

function Upload({ label, select }: { label: string; select: (file?: File) => void }) {
  return <label>{label}
    <input type="file" accept=".json,application/json" onChange={e => select(e.target.files?.[0])} />
  </label>
}

function Response({ form, preview }: { form: Review; preview: string | null }) {
  const [choice, choose] = useState(form.form ? "preview" : "upload")
  const [file, select] = useState<File>()
  const [request, submit] = useState<Request>()
  const response = choice === "preview" ? preview : choice === "upload" ? file : { sample: "hn-" + choice + "-response" }
  return <section className="hn-response" aria-label="Response check">
    <div className="hn-card hn-pad">
      <h3>Check a QuestionnaireResponse</h3>
      <p>{choice === "untouched" ? "In this synthetic Refero test, the untouched Bokmål form produced false automatically. The response omits the form version and language." :
        choice === "preview" ? "Enter synthetic answers in Preview. The in-progress draft omits subject and language." :
        "Use a synthetic response for the exact version and language of this form."}</p>
      <form className="hn-controls" onChange={() => submit(undefined)} onSubmit={e => {
        e.preventDefault()
        if (response) submit({ action: "response", source: form.target || form.source, response, date: form.date, mode: form.mode })
      }}>
        <label>Response source
          <select value={choice} onChange={e => { choose(e.target.value); select(undefined) }}>
            {form.form && <option value="preview">Preview draft</option>}
            <option value="upload">Upload R4 response</option>
            {Object.entries(languages).map(([key, language]) =>
              <option key={key} value={key}>Follow-up example · {language}</option>)}
            <option value="untouched">Refero example · Untouched form</option>
          </select>
        </label>
        {choice === "upload" && <Upload label="Response file" select={select} />}
        <button className="btn primary" disabled={!response || !!request}><FileSearch aria-hidden />Check response</button>
      </form>
    </div>
    {request && <Check request={request}>{result => <div className="hn-card">
      <div className="bar hn-head"><h2>Response findings</h2>
        <Status review={result} />
        <Save name="response-result.json" label="Response result" raw={result.result} />
      </div>
      <Findings review={result} />
      <Files review={result} />
    </div>}</Check>}
  </section>
}

function Output({ result }: { result: Review }) {
  const { form, action, target, data } = result
  const [view, setView] = useState(form ? "Preview" : "Findings")
  const [draft, setDraft] = useState<{ raw: string | null; revision: number }>({ raw: null, revision: 0 })
  const onResponse = useCallback((raw: string | null) =>
    setDraft(old => raw === old.raw ? old : { raw, revision: old.revision + 1 }), [])
  const tabs = [
    ["Preview", ClipboardList, !!form],
    ["Findings", ListChecks, true],
    ["Response", MessagesSquare, !!form || action === "inspect"],
    ["Files", Braces, true],
  ] as const
  const label = action === "task" ? "Task inspection" : action === "authoring" ? "Authoring comparison"
    : target ? "Questionnaire draft" : "Questionnaire review"
  const identity = form && typeof form.url === "string" ? form.url +
    (typeof form.version === "string" ? "|" + form.version : "") : ""
  return <>
    {action === "project" && <ConversionNotice language={data.requestedLanguage} />}
    <section className="hn-card" aria-label="Review result">
      <div className="hn-head bar">
        <div>
          <div className="hn-title"><h2>{label}</h2>
            {typeof form?.language === "string" && <span className="pill">{form.language}</span>}
            <Status review={result} />
          </div>
          {identity && <code>{identity}</code>}
        </div>
        <div className="hn-actions">
          <Save name={action + "-result.json"} raw={result.result} label="Result JSON" />
          {target && <Save name="questionnaire.json" label="Download draft" raw={target} primary />}
        </div>
      </div>
      <nav className="hn-tabs" aria-label="Helsenorge views">
        {tabs.map(([name, Icon, visible]) => visible && <button key={name}
          aria-current={view === name ? "page" : undefined} onClick={() => setView(name)}>
          <Icon size={16} aria-hidden />{name}
          {name === "Findings" && <span aria-hidden className="counter">{data.issues.length}</span>}
        </button>)}
      </nav>
      {view === "Findings" && <Findings review={result} />}
      {view === "Files" && <Files review={result} />}
    </section>
    {form && <div hidden={view !== "Preview"}>
      <QuestionnairePreview questionnaire={form} release={release} date={result.date} onResponse={onResponse}
        prompts={form.language === "nb" || form.language === "nn" ? prompts[form.language] : undefined} />
    </div>}
    {(!!form || action === "inspect") && <div hidden={view !== "Response"}>
      <Response key={draft.revision} form={result} preview={draft.raw} />
    </div>}
  </>
}

function Authoring({ date, mode = "extended" }: Props) {
  const [pair, choose] = useState("short")
  const [source, selectSource] = useState<File>()
  const [reExport, selectExport] = useState<File>()
  const [request, submit] = useState<Request>()
  const sample = useMemo<Request | undefined>(() => {
    if (pair !== "upload") return { date, mode, action: "authoring",
      source: { sample: "hn-" + pair + "-input" }, reExport: { sample: "hn-" + pair + "-output" } }
  }, [date, mode, pair])
  const check = sample || request
  return <>
    <form className="hn-card hn-pad" onChange={() => submit(undefined)} onSubmit={e => {
      e.preventDefault()
      if (source && reExport && !sample) submit({ date, mode, action: "authoring", source, reExport })
    }}>
      <h3>Compare a form before and after editing</h3>
      <p>Use an R4 Questionnaire or a Structor searchset Bundle for each file. Inspect attached Task collections separately in Task / Bundle.</p>
      <div className="hn-controls">
        <label>Files to compare
          <select value={pair} onChange={e => { choose(e.target.value); selectSource(undefined); selectExport(undefined) }}>
            <option value="short">Example · Missing language variants</option>
            <option value="regional">Example · Regional language tags</option>
            <option value="versions">Example · Mixed form versions</option>
            <option value="collision">Example · Same code in two systems</option>
            <option value="distinct">Example · Distinct option codes</option>
            <option value="upload">Upload two files</option>
          </select>
        </label>
      </div>
      {!sample && <div className="hn-controls hn-pair">
        <Upload label="Original file" select={selectSource} />
        <Upload label="Re-exported file" select={selectExport} />
        <button className="btn primary" disabled={!source || !reExport || !!request}>
          <GitCompareArrows aria-hidden />Compare files
        </button>
      </div>}
      <p>{sample ? "These synthetic examples use saved Structor inputs and outputs. The comparison runs locally." :
        "Synthetic UTF-8 JSON only · 256 KiB per file. Changing a file clears the report."}</p>
    </form>
    {check && <Check request={check}>{result => <Output result={result} />}</Check>}
  </>
}

function Inputs({ workflow, active }: { workflow: Exclude<Workflow, "Authoring">; active: Props }) {
  const task = workflow === "Task / Bundle"
  const template = workflow === "Web Template"
  const current = active.release === release && active.source
  const [source, choose] = useState(task || template ? "example" : current ? "current" : "upload")
  const [file, select] = useState<File>()
  const [mapping, attach] = useState<File>()
  const [translate, localize] = useState(false)
  const [language, change] = useState("nb")
  const [mode, setMode] = useState<Mode>(template ? "extended" : active.mode || "extended")
  const [request, submit] = useState<Request>()
  const { date } = active
  const sample = useMemo<Request | undefined>(() => {
    if (source !== "example") return
    if (task) return { date, mode, action: "task", source: { sample: "hn-task" } }
    return { date, mode, action: "project", language, source: { sample: "hn-wt" }, mapping: { sample: "hn-map" } }
  }, [date, language, mode, source, task])
  const input = source === "current" ? current : file
  const mapped = template || translate
  const action = task ? "Inspect task" : mapped ? "Create draft" : "Inspect form"
  const title = template ? "openEHR Web Template" : task ? "Task or Bundle" : "R4 Questionnaire"
  const check = sample || request
  return <>
    <form className="hn-card hn-pad" onChange={() => submit(undefined)} onSubmit={e => {
      e.preventDefault()
      if (!input || sample) return
      if (mapped && mapping) submit({ date, mode, action: template ? "project" : "localize", source: input, mapping, language })
      else if (!mapped) submit({ date, mode, action: task ? "task" : "inspect", source: input })
    }}>
      <div className="hn-controls">
        <label>{title}
          <select value={source} aria-label={"Form source · " + title} onChange={e => {
            choose(e.target.value); select(undefined); attach(undefined); localize(false); change("nb")
            setMode(template ? "extended" : active.mode || "extended")
          }}>
            {template && <option value="example">Example · Consultation follow-up</option>}
            {task && <option value="example">Attached forms · Example Bundle</option>}
            {!template && !task && <option value="current" disabled={!current}>
              {current ? "Current workbench Questionnaire" : "No R4 Questionnaire in workbench"}
            </option>}
            <option value="upload">Upload {title}</option>
          </select>
        </label>
        {mapped && <label>Projection mode
          <select value={mode} onChange={e => setMode(e.target.value as Mode)}>
            <option value="extended">Extended</option><option value="strict">Strict</option>
          </select>
        </label>}
        {sample && template && <div className="hn-locales" role="group" aria-label="Draft language">
          <span><Languages size={15} aria-hidden />Draft language</span>
          <div className="hn-switch">
            {(Object.keys(languages) as Language[]).map(key =>
              <button key={key} type="button" aria-pressed={language === key}
                onClick={() => change(key)}>{languages[key]}</button>)}
          </div>
        </div>}
        {!template && !task && <label className="hn-toggle">
          <input type="checkbox" checked={translate} onChange={e => { localize(e.target.checked); attach(undefined) }} />
          Apply translation manifest
        </label>}
      </div>
      {!sample && <div className="hn-controls">
        {source === "upload" && <Upload label={title + " file"} select={select} />}
        {mapped && <>
          <Upload label="Translation manifest" select={attach} />
          <label>Language tag<input type="text" required maxLength={48} pattern="[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8})*"
            autoComplete="off" spellCheck={false} value={language} onChange={e => change(e.target.value)} /></label>
        </>}
        <button className="btn primary" disabled={!input || !!request || (mapped && (!mapping || !language))}>
          <FileSearch aria-hidden />{action}
        </button>
      </div>}
      <p>{sample ? task ? "Inspect attached variants and the Task focus. No references are fetched." :
        "Labels and form identities come from the example manifest. Switching inputs clears answers." :
        "Synthetic UTF-8 JSON only · " + (task ? "1 MiB per Task or Bundle" : "256 KiB per file")}</p>
    </form>
    {check && <Check request={check}>{result => <Output result={result} />}</Check>}
  </>
}

export function HelsenorgePanel(active: Props) {
  const [workflow, choose] = useState<Workflow>("Web Template")
  return <div className="hn-root">
    <header className="hn-heading">
      <div>
        <div className="hn-title"><h1>Helsenorge review</h1><span className="pill">FHIR R4 · {release}</span></div>
        <p>Local SDF checks for synthetic data only. No submission or conformance claim.</p>
      </div>
      <div className="hn-switch" role="group" aria-label="Review workflow">
        {workflows.map(([name, Icon]) => <button type="button" key={name}
          aria-pressed={workflow === name} onClick={() => choose(name)}><Icon size={16} aria-hidden />{name}</button>)}
      </div>
    </header>
    {workflow === "Authoring" ? <Authoring {...active} /> : <Inputs key={workflow} workflow={workflow} active={active} />}
  </div>
}
