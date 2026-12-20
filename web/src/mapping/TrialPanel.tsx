import { useEffect, useRef, useState } from "react"
import { Download, FlaskConical, LoaderCircle, Plus, ShieldCheck } from "lucide-react"
import { download, example, readFile } from "../api"
import { display } from "../files"
import { diagnostic, today } from "../workspace"
import { checkPlan, execute, targetFor, type MappingSet, type Result, type Route, type Trial, type TrialInput } from "./model"

function blankRows(route: Route, event: number): TrialInput[] {
  return route.sourceAliases.map((alias, i) => ({
    inputId: "input-" + ((event - 1) * route.sourceAliases.length + i + 1),
    eventId: "event-" + event, alias, input: "", context: "",
  }))
}

type Props = { set: MappingSet; route: Route; roundtrip: boolean; onTrial: (trial?: Trial) => void; response: string | null }

export function TrialPanel({ set, route, roundtrip, onTrial, response }: Props) {
  const [date, setDate] = useState(today)
  const [plan, setPlan] = useState<Result>()
  const [returnPlan, setReturnPlan] = useState<Result>()
  const [inputs, setInputs] = useState(() => blankRows(route, 1))
  const [busy, wait] = useState(false)
  const [error, warn] = useState("")
  const alive = useRef(true)
  useEffect(() => () => { alive.current = false }, [])
  const paired = set.revision.routes.find(r => r.id === route.pairedRouteId)
  const assessment = set.inspection.data.routes?.find(r => r.routeId === route.id)?.assessment
  const ready = !!plan?.data.plan && (!roundtrip || !!returnPlan?.data.plan)
  const missing = inputs.some(i => !i.input || !i.context || (roundtrip && !i.returnContext))
  const trial = set.trial?.data
  const multi = route.sourceAliases.length > 1
  const events = inputs.length / route.sourceAliases.length
  const blocked = trial?.report.status === "blocked"
  const testKeys = route.sourceAliases.map(alias => {
    const form = route.direction === "reverse" ? alias : targetFor(route, alias)
    const q = set.revision.models.find(m => m.alias === form)
    if (q?.canonical === "https://example.org/fhir/Questionnaire/measurement-notes") return "measurements"
    if (q?.canonical === "https://example.org/fhir/Questionnaire/medication-intake") return "medicines"
  })
  async function task(work: () => Promise<void>) {
    wait(true)
    onTrial()
    warn("")
    try { await work() }
    catch (e) { warn(diagnostic(e)) }
    finally { wait(false) }
  }
  function check() {
    setPlan(undefined)
    setReturnPlan(undefined)
    void task(async () => {
      const next = await checkPlan(set, route, date)
      if (paired && next.data.plan && alive.current) setReturnPlan(await checkPlan(set, paired, date))
      setPlan(next)
    })
  }
  function runTrial() {
    if (!plan || !ready || missing) return
    void task(async () => {
      const value = await execute(set, route, date, inputs, plan, roundtrip ? returnPlan : undefined)
      if (alive.current) onTrial(value)
    })
  }
  function loadTest() {
    void task(async () => {
      const rows = await Promise.all(blankRows(route, 1).map(async (row, i) => {
        const prefix = "mapping-" + testKeys[i] + "-"
        const context = await example(prefix + "context")
        const input = await example(prefix + (route.direction === "forward" ? "composition" : "response"))
        return { ...row, input, context, returnContext: context }
      }))
      setInputs(rows)
    })
  }
  function patch(index: number, name: string, value: string) {
    onTrial()
    setInputs(old => old.map((row, i) => i === index ? { ...row, [name]: value } : row))
  }
  function upload(index: number, name: "input" | "context" | "returnContext", file?: File) {
    patch(index, name, "")
    if (file) void task(async () => patch(index, name, await readFile(file)))
  }
  const blockers = [plan, roundtrip ? returnPlan : undefined].flatMap(p => p?.data.report.blockers ?? [])
  return <section className="report ms-trial">
    <div className="bar">
      <h2>{roundtrip ? "Instance round trip" : "Synthetic trial"}</h2>
      <label>Report date <input type="date" value={date} disabled={busy} onChange={e => {
        setDate(e.target.value)
        setPlan(undefined)
        setReturnPlan(undefined)
        onTrial()
      }} /></label>
      <button className="btn" onClick={check} disabled={busy || !date}><ShieldCheck />Check plan</button>
    </div>
    <p>Each plan applies to this revision, route and report date. The date supplies no clinical timing.
      {roundtrip && " The return leg reads the actual first output, with its own explicit context."}</p>
    {assessment && <div className="metrics">
      <div>Execution<strong>{assessment.executionStatus}</strong>{assessment.blockers.join(", ")}</div>
      <div>Target coverage<strong>{assessment.coverage.selected} selected</strong>
        {assessment.coverage.uncovered} uncovered · {assessment.coverage.excluded} excluded</div>
      <div>Clinical approval<strong>Unapproved</strong>Independent validation is separate.</div>
    </div>}
    {roundtrip && !paired && <p>No paired return route has been registered.</p>}
    {!!assessment?.requiredContextKeys.length && <p>Required context · {assessment.requiredContextKeys.join(", ")}</p>}
    {plan && <div className={ready ? "success" : "error"}>
      <strong>{ready ? "Plan ready" : "Plan blocked"}</strong> {blockers.join(", ")}
    </div>}
    {plan && <details><summary>Plan and verification evidence</summary>
      {[plan, returnPlan].map((p, i) => p && <div key={i}>
        <pre>{display(p.data.plan || p.raw)}</pre>
        <button className="btn" onClick={() => download("plan-check-" + i + ".json", p.raw)}><Download />Save check</button>
      </div>)}
    </details>}
    <div className="bar">
      <h3>Inputs · {route.direction === "forward" ? "COMPOSITION" : "QuestionnaireResponse"}</h3>
      {response && route.direction === "reverse" && !multi && <button className="btn"
        disabled={busy} onClick={() => patch(0, "input", response)}>Use in-progress preview</button>}
      {testKeys.length > 0 && testKeys.every(Boolean) && <button className="btn"
        disabled={busy} onClick={loadTest}>Load test inputs</button>}
    </div>
    <p>Choose synthetic JSON files. Use separate context for the return leg.
      {testKeys.every(Boolean) && " Load test inputs uses the fixture’s explicit context for both legs."}</p>
    {inputs.map((row, i) => <div key={row.inputId} className="settings">
      {multi && <strong>{row.alias} · {row.inputId} · {row.eventId}</strong>}
      <div className="ms-inputs">
        {(["input", "context", "returnContext"] as const).map((name, n) => {
          if (!roundtrip && n === 2) return null
          const label = ["Synthetic input", "Execution context", "Return context"][n]
          return <label key={name}>{label} {row[name] && "· loaded"}
            <input aria-label={label + (multi ? " " + row.inputId : "")} type="file" accept=".json" disabled={busy}
              onChange={e => { upload(i, name, e.target.files?.[0]); e.target.value = "" }} />
          </label>
        })}
      </div>
    </div>)}
    {multi && <div className="buttons">
      {events > 1 && <button className="btn" disabled={busy} onClick={() => {
        setInputs(inputs.slice(0, -route.sourceAliases.length))
        onTrial()
      }}>Remove last event</button>}
      <button className="btn" disabled={busy || inputs.length + route.sourceAliases.length > 256} onClick={() => {
        setInputs([...inputs, ...blankRows(route, events + 1)])
        onTrial()
      }}><Plus />Add event</button>
    </div>}
    {error && <div role="alert" className="error">{error}</div>}
    <div className="buttons">
      {busy && <LoaderCircle size={18} className="spin" />}
      <button className="btn primary" disabled={!ready || missing || busy} onClick={runTrial}>
        <FlaskConical />{roundtrip ? "Run instance round trip" : "Run trial"}
      </button>
    </div>
    {trial && <div className="ms-stack">
      <div className={blocked ? "error" : "success"}>
        <strong>{blocked ? "Trial blocked" : trial.comparison ? "Round trip " + trial.comparison.status : "Trial completed"}</strong>
        {" "}{trial.report.blockers.join(", ")}
      </div>
      {trial.comparison && <p>{trial.comparison.scope} · {trial.comparison.checks.join(", ")}</p>}
      {trial.receipts?.map((r, i) => <details key={i}>
        <summary>{r.direction} · {r.id} · {r.status}</summary>
        <pre>{display(r.report)}</pre>
      </details>)}
      {!!set.trial?.assets.length && <p>Verified outputs are available in Source &amp; target and Export.</p>}
    </div>}
  </section>
}
