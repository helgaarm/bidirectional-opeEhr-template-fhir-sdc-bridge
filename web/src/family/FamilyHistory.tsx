import { useLayoutEffect, useRef, useState, type ReactNode } from "react"
import {
  ArrowDown, ArrowUp, CalendarDays, CircleCheck, ClipboardCheck, ClipboardList, Download,
  FileText, LoaderCircle, Plus, RotateCcw, Trash2, UserRound, Users,
} from "lucide-react"
import { download, run } from "../api"
import { ConversionNotice } from "../ConversionNotice"
import {
  blank, events, example, labels, move, nextRelative, personalChoices, relativeChoices, submission,
  type Choice, type Draft, type Relative,
} from "./model"
import { verifyReview, type Review } from "./review"
import "./family.css"

type Person = "patient" | Relative
type Result = "checking" | "failed" | Review

function Question<T extends Choice>({ id, choices, answer, onChange, children }: {
  id: Person
  choices: readonly T[]
  answer?: T
  onChange: (value?: T) => void
  children?: ReactNode
}) {
  const relative = id === "patient" ? undefined : events[id]
  const name = relative?.name ?? "Patient"
  const key = "fh-" + id
  return <fieldset id={key} aria-labelledby={key + "-name"}
    aria-describedby={relative ? "fh-question " + key + "-event" : "fh-question"}>
    <div className="fh-row">
      <div className="fh-subject">
        {relative ? <Users size={18} aria-hidden /> : <UserRound size={18} aria-hidden />}
        <h3 id={key + "-name"}>{name}</h3>
        {relative ? <span id={key + "-event"} className="fh-event">
          <CalendarDays size={14} aria-hidden />Event <time>{relative.date}</time>
        </span> : <span className="pill">Respondent</span>}
      </div>
      <div className="fh-tools">
        <button type="button" className="fh-clear" aria-label={"Clear answer for " + name} disabled={!answer}
          onClick={() => onChange()}>Clear</button>
        {children}
      </div>
    </div>
    <div className="fh-options">
      {choices.map(choice => <label key={choice}>
        <input type="radio" required name={key} value={choice} checked={answer === choice}
          aria-describedby={choice === "withheld" || choice === "absent" ? "fh-" + choice : undefined}
          onChange={() => onChange(choice)} />
        {labels[choice]}
      </label>)}
    </div>
  </fieldset>
}

function Summary({ draft, result, review }: { draft: Draft; result?: Result; review: () => void }) {
  const checked = typeof result === "object" ? result : undefined
  const { personal, relatives } = checked?.request ?? draft
  const entries = [{ name: "Patient", date: "", choice: personal },
    ...relatives.map(({ id, choice }) => ({ ...events[id], choice }))]
  const count = entries.filter(entry => entry.choice).length
  const complete = !!submission(draft)
  return <aside className="fh-card fh-summary" aria-labelledby="fh-summary">
    <h2 id="fh-summary"><ClipboardList size={19} aria-hidden />Interview summary</h2>
    <p role="status" className="fh-row">
      <span>{count} of {entries.length} answered</span>
      {result === "checking" && <span>Checking locally…</span>}
      {checked && <strong><CircleCheck size={15} aria-hidden /> Review ready</strong>}
    </p>
    <progress aria-label="Questions answered" max={entries.length} value={count} />
    <dl>
      {entries.map(({ name, date, choice }) => <div className="fh-row" key={name}>
        <dt>{name}{date && <time>{date}</time>}</dt>
        <dd className={choice && "fh-answer"}>{choice ? labels[choice] : "Unanswered"}</dd>
      </div>)}
    </dl>
    {result === "failed" ? <p role="alert" className="error">
      Could not verify the review. Check your answers and try again.
    </p> : <p>{checked ? "The choices above match the returned sample. Editing any answer clears this review."
      : complete ? "Review the choices locally before downloading the results."
      : "Choose an answer for each person to review this interview."}</p>}
    {checked && <ConversionNotice />}
    <button type="button" className="btn primary" disabled={!complete || result === "checking" || !!checked} onClick={review}>
      {result === "checking" ? <LoaderCircle className="spin" aria-hidden /> : <ClipboardCheck aria-hidden />}
      Review answers
    </button>
    <button type="button" className="btn" disabled={!checked}
      onClick={() => checked && download("family-history-review.json", checked.raw)}>
      <Download aria-hidden />Download review
    </button>
    <p className="fh-limit">The JSON includes the in-progress FHIR R4 response, openEHR composition and supporting evidence.
      {" "}For local testing only. No clinical approval or record submission.</p>
  </aside>
}

export function FamilyHistory() {
  const [draft, setDraft] = useState(blank)
  const [result, setResult] = useState<Result>()
  const revision = useRef(0)
  const focus = useRef<Person>(undefined)
  const next = nextRelative(draft)

  useLayoutEffect(() => () => { revision.current++ }, [])
  useLayoutEffect(() => {
    if (!focus.current) return
    const group = document.getElementById("fh-" + focus.current)
    const radio = group?.querySelector<HTMLInputElement>("input:checked") ?? group?.querySelector("input")
    radio?.focus()
    focus.current = undefined
  }, [draft])

  function edit(value: Draft, focusOn?: Person) {
    revision.current++
    setResult(undefined)
    focus.current = focusOn
    setDraft(value)
  }

  async function review() {
    const request = submission(draft)
    if (!request || (result && result !== "failed")) return
    const current = ++revision.current
    setResult("checking")
    try {
      const reply = await run({ op: "family", source: JSON.stringify(request) })
      if (current !== revision.current) return
      const value = await verifyReview(reply.result, request)
      if (current === revision.current) setResult(value)
    } catch {
      if (current === revision.current) setResult("failed")
    }
  }

  const { relatives } = draft
  return <section className="page fh-root" lang="en" aria-labelledby="fh-title">
    <header className="fh-row">
      <div>
        <div className="fh-title"><h1 id="fh-title">Family history</h1><span className="pill">Synthetic only</span></div>
        <p>The index patient answers about themselves and each relative. Leaving this page clears the interview.</p>
      </div>
      <div className="fh-actions">
        <button className="btn" onClick={() => edit(example())}><FileText aria-hidden />Load reviewed example</button>
        <button className="btn" onClick={() => edit(blank())}><RotateCcw aria-hidden />Start over</button>
      </div>
    </header>
    <div className="fh-columns">
      <form className="fh-card fh-form" autoComplete="off" aria-labelledby="fh-question" onSubmit={e => e.preventDefault()}>
        <div className="fh-intro">
          <h2 id="fh-question">Prior symptom reported?</h2>
          <p>Choose one answer per person. Select <b>No</b> only if the patient reports no prior symptom.</p>
        </div>
        <Question id="patient" choices={personalChoices} answer={draft.personal}
          onChange={personal => edit({ ...draft, personal }, personal ? undefined : "patient")} />
        <div className="fh-guide">
          <div><b>Answer withheld</b><p id="fh-withheld">The record keeps the question and gives “withheld” as the reason for the missing answer.</p></div>
          <div><b>Details absent</b><p id="fh-absent">The relative and event are recorded without a symptom question.</p></div>
        </div>
        {relatives.map(({ id, choice }, index) => {
          const { name } = events[id]
          const up = "Move " + name + " up"
          const down = "Move " + name + " down"
          const remove = "Remove " + name
          return <Question key={id} id={id} choices={relativeChoices} answer={choice}
            onChange={value => edit({ ...draft, relatives: relatives.map(row =>
              row.id === id ? { id, choice: value } : row) }, value ? undefined : id)}>
            <button type="button" className="icon" aria-label={up} title={up} disabled={index === 0}
              onClick={() => edit(move(draft, index, -1), id)}><ArrowUp size={16} aria-hidden /></button>
            <button type="button" className="icon" aria-label={down} title={down} disabled={index === relatives.length - 1}
              onClick={() => edit(move(draft, index, 1), id)}><ArrowDown size={16} aria-hidden /></button>
            <button type="button" className="icon fh-remove" aria-label={remove} title={remove} disabled={relatives.length === 1}
              onClick={() => edit({ ...draft, relatives: relatives.filter(row => row.id !== id) },
                (relatives[index + 1] ?? relatives[index - 1]).id)}><Trash2 size={16} aria-hidden /></button>
          </Question>
        })}
        <footer className="fh-row">
          <button type="button" className="btn" disabled={!next}
            onClick={() => next && edit({ ...draft, relatives: [...relatives, { id: next }] }, next)}>
            <Plus aria-hidden />Add relative
          </button>
          <span>1 to 3 relatives</span>
        </footer>
      </form>
      <Summary draft={draft} result={result} review={review} />
    </div>
  </section>
}
