import { useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import {
  ArrowRightLeft, BookOpen, Braces, ChevronDown, CircleHelp, ClipboardList, Download, FileChartColumn,
  GitCompareArrows, Languages, LibraryBig, LoaderCircle, Network, PanelsTopLeft, SlidersHorizontal, Upload, Users, X,
} from "lucide-react"
import "./style.css"
import logo from "./bridge.svg"
import { formatsEnabled } from "./api"
import { convert, diagnostic, sample, today, type Document, type Workspace } from "./workspace"
import { Files, Help, Library, ModelDialog, Report, SourceView } from "./panels"
import { Mapping } from "./Mapping"
import { RoundTrip } from "./compare/RoundTrip"
import { SemanticReview } from "./review/SemanticReview"
import { QuestionnairePreview } from "./preview/QuestionnairePreview"
import { HelsenorgePanel } from "./helsenorge/HelsenorgePanel"
import { FamilyHistory } from "./family/FamilyHistory"
import { ConversionNotice } from "./ConversionNotice"

const nav = [["Workbench", PanelsTopLeft], ["Model library", LibraryBig], ["Semantic review", Network],
  ["Helsenorge", Languages], ["Family history", Users]] as const
const tabs = [["Mapping", GitCompareArrows], ["Form preview", ClipboardList], ["Source & target", Braces],
  ["Round trip", ArrowRightLeft], ["Report", FileChartColumn]] as const
type Page = typeof nav[number][0]
type Tab = typeof tabs[number][0]
type Modal = "Help" | "Export files" | "Import model" | "Configure conversion"

function App() {
  const [page, setPage] = useState<Page>("Workbench")
  const [tab, setTab] = useState<Tab>("Mapping")
  const [visited, visit] = useState<Set<string>>(new Set())
  const [workspace, setWorkspace] = useState<Workspace>()
  const [response, setResponse] = useState<string | null>(null)
  const [formats, setFormats] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [modal, setModal] = useState<Modal>()
  const [session, setSession] = useState(0)
  const dialog = useRef<HTMLDialogElement>(null)

  function navigate(next: Page, view = tab) {
    setPage(next)
    setTab(view)
    visit(old => new Set([...old, next, view]))
    window.scrollTo(0, 0)
  }
  function show(value?: Modal) {
    setError("")
    setModal(value)
  }
  useEffect(() => {
    if (modal) dialog.current?.showModal()
    else dialog.current?.close()
  }, [modal])

  async function open(input: string | Document, initial = false) {
    if (busy) return
    setBusy(true)
    setError("")
    try {
      if (initial) setFormats(await formatsEnabled())
      const doc = typeof input === "string" ? await sample(input) : input
      const next = await convert(doc)
      show()
      setResponse(null)
      setSession(s => s + 1)
      setWorkspace(next)
      const view = next.expressionSource ? "Form preview" : next.target ? "Mapping" : "Report"
      visit(new Set([view]))
      navigate("Workbench", view)
    } catch (e) {
      setError(diagnostic(e))
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => { void open("vitals", true) }, [])

  const alert = error && <div className="error" role="alert">{error}</div>
  const w = workspace
  const q = w?.format === "fhir" ? w.source : undefined
  const importing = modal === "Import model" || modal === "Configure conversion"
  return <>
    <header className="mast">
      <div className="mast-inner">
        <div className="brand"><img src={logo} width="36" alt="" />Bridge</div>
        <nav aria-label="Workspace">
          {nav.map(([name, Icon]) => <button key={name} aria-current={page === name ? "page" : undefined}
            onClick={() => navigate(name)} disabled={busy}><Icon size={17} />{name}</button>)}
        </nav>
        <div className="meta"><span><i />Local mode</span><button onClick={() => show("Help")} disabled={busy}
          aria-label="Help"><CircleHelp size={18} />Help</button></div>
      </div>
    </header>
    <main>
      {busy && <div className="progress" role="status"><LoaderCircle className="spin" size={16} />Converting locally…</div>}
      {!modal && alert}
      {!w && <div className="placeholder">
        {busy ? <LoaderCircle size={26} className="spin" /> : <button className="btn" onClick={() => open("vitals", true)}>Retry</button>}
      </div>}
      <section hidden={page !== "Workbench"} aria-label="Model workbench">
        <div className="toolbar">
          <div className="bar">
            <div className="current">
              <h1><button disabled={busy} title="Choose a model" onClick={() => navigate("Model library")}>
                <span>{w?.title || "Model workbench"}</span><ChevronDown size={19} /></button></h1>
              {w && <span className="pill">{w.key ? "Example" : "Imported"}</span>}
            </div>
            <div className="actions">
              <button className="btn" onClick={() => show("Import model")} disabled={busy}><Upload />Import</button>
              <button className="btn" onClick={() => show("Configure conversion")} disabled={busy || !w}>
                <SlidersHorizontal />Configure</button>
              <button className="btn primary" disabled={busy || !w} onClick={() => show("Export files")}>
                <Download />Export<ChevronDown size={14} /></button>
            </div>
          </div>
          {w && <nav className="tabs" aria-label="Model views">
            {tabs.map(([name, Icon]) => <button key={name} aria-current={tab === name ? "page" : undefined}
              disabled={busy || (name === "Form preview" && !w.questionnaire)}
              onClick={() => navigate("Workbench", name)}>
              <Icon size={16} />{name}{name === "Report" && w.report.losses.length > 0 &&
                <span className="counter">{w.report.losses.length}</span>}
            </button>)}
          </nav>}
        </div>
        {w && <div className="page model" key={session}>
          <ConversionNotice />
          {!w.target && tab !== "Report" && <p className="error">{w.format === "fhir"
            ? "Draft OPT blocked. You can inspect the original form in Source & target."
            : "Questionnaire projection blocked."} See Report for the reasons.</p>}
          <div hidden={tab !== "Mapping"}>
            <Mapping w={w} report={() => navigate("Workbench", "Report")} configure={() => show("Configure conversion")} />
          </div>
          {visited.has("Form preview") && w.questionnaire && <div hidden={tab !== "Form preview"}>
            <QuestionnairePreview questionnaire={w.questionnaire} release={w.release}
              expressionSource={w.expressionSource} date={w.date} onResponse={setResponse} />
          </div>}
          {visited.has("Source & target") && <div hidden={tab !== "Source & target"}><SourceView w={w} /></div>}
          {visited.has("Report") && <div hidden={tab !== "Report"}><Report w={w} configure={() => show("Configure conversion")} /></div>}
          {visited.has("Round trip") && <div hidden={tab !== "Round trip"}>
            <RoundTrip {...w} formats={formats} />
          </div>}
        </div>}
      </section>
      {page === "Model library" && <div className="page">
        <Library formats={formats} open={open} busy={busy} importFile={() => show("Import model")} />
      </div>}
      {visited.has("Semantic review") && <div className="page" hidden={page !== "Semantic review"} key={session}>
        <SemanticReview source={w?.release === "4.0.1" ? q : undefined} template={w?.format === "wt" ? w.source : undefined} />
      </div>}
      {visited.has("Helsenorge") && <div className="page" hidden={page !== "Helsenorge"} key={"hn-" + session}>
        <HelsenorgePanel source={q ?? (w?.questionnaire ? w.target : undefined)} release={w?.release}
          mode={w?.mode} date={w?.date ?? today()} />
      </div>}
      {page === "Family history" && <FamilyHistory key={"family-" + session} />}
    </main>
    <dialog ref={dialog} aria-labelledby="dialog-title" onCancel={e => { e.preventDefault(); if (!busy) show() }}>
      <div className="dialog-head">
        <h2 id="dialog-title">{modal === "Help" ? <><BookOpen size={19} /> Workbench guide</> : modal}</h2>
        <button className="icon" aria-label="Close" disabled={busy} onClick={() => show()}><X size={19} /></button>
      </div>
      {modal && <div className="dialog-body">
        {modal === "Help" && <Help formats={formats} />}
        {modal === "Export files" && w && <Files w={w} response={response} enabled={formats} />}
        {importing && <ModelDialog initial={modal === "Configure conversion" ? w : undefined}
          formatsEnabled={formats} busy={busy} submit={open} failure={alert} />}
      </div>}
    </dialog>
  </>
}

createRoot(document.getElementById("root")!).render(<App />)
