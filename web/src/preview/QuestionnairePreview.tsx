import { createContext, useContext, useEffect, useId, useMemo, useRef, useState } from 'react'
import { CircleAlert, Download, FileJson2, FlaskConical, LockKeyhole, Plus, Trash2 } from 'lucide-react'
import { download, run } from '../api'
import { display } from '../files'
import { applyEvaluation, expressionRequest, type Evaluation } from './expressions'
import { blank, buildForm, MAX_REPEATS, MAX_ROWS, newRowSize, preview, type Form, type Item, type Row, type View } from './model'
import './preview.css'

const defaults = {
  lang: "en", yes: "Yes", no: "No", unset: "Unset", choose: "Select an option",
  required: "Required for completion", safety: "Synthetic answers only. Keep patient data out.",
}
const Prompts = createContext<typeof defaults & { language?: string }>(defaults)

type Props = {
  prompts?: typeof defaults
  questionnaire: Record<string, unknown>, release: string, expressionSource?: string, date: string,
  onResponse: (json: string | null) => void
}

type State = {
  form: Form, phase?: 'initialize' | 'recalculate', error?: string, evaluation?: Evaluation, started?: boolean
}

function replace<T>(array: T[], index: number, value: T) {
  return array.map((v, i) => index === i ? value : v)
}

function codingScope({ system, version }: Item['options'][number]) {
  return 'System ' + (system || 'unspecified') + ' · Version ' + (version || 'unspecified')
}

function Input({ item, row, error, update }: {
  item: Item, row: Row, error?: string, update: (row: Row) => void
}) {
  const id = useId()
  const prompts = useContext(Prompts)
  const [first] = item.options
  const mixed = item.options.some(option => option.system !== first.system || option.version !== first.version)
  const selected = item.options.find((_, index) => String(index) === row.value)
  const coding = selected ?? (mixed ? undefined : first)
  const help = [error && id + '-error', (item.type === 'quantity' || coding) && id + '-hint'].filter(Boolean).join(' ') || undefined
  const edit = (value: string) => update({ ...row, value })
  const common = {
    id, 'aria-label': item.title, 'aria-required': item.required, 'aria-invalid': !!error,
    'aria-describedby': help, value: row.value,
    onChange: (e: { currentTarget: { value: string } }) => edit(e.currentTarget.value)
  }
  const numeric = ['integer', 'decimal', 'quantity'].includes(item.type)
  return <>
    {item.type === 'boolean' ?
      <div className="qp-radio" lang={prompts.lang} role="radiogroup" aria-label={item.title} aria-required={item.required}>
        {[['true', prompts.yes], ['false', prompts.no], ['', prompts.unset]].map(([v, label]) =>
          <label key={v}>
            <input type="radio" name={id} value={v} checked={row.value === v}
              disabled={item.readOnly} onChange={() => edit(v)} />{label}
          </label>)}
      </div>
      : item.options.length ?
        <select {...common} disabled={item.readOnly}>
          <option lang={prompts.lang} value="">{prompts.choose}</option>
          {item.options.map((option, i) => <option key={i} value={i}>
            {option.display ? `${option.display} (${option.code})` : option.code}
            {mixed && ' · ' + codingScope(option)}
          </option>)}
        </select>
      : item.type === 'text' ?
        <textarea {...common} readOnly={item.readOnly} rows={2} />
      : <div className={item.type === 'quantity' ? 'qp-quantity' : ''}>
          <input {...common} type="text" readOnly={item.readOnly}
            inputMode={numeric ? item.type === 'integer' ? 'numeric' : 'decimal' : 'text'}
            placeholder={item.type === 'date' ? 'YYYY-MM-DD' : item.type === 'quantity' ? 'Value' : undefined} />
          {item.type === 'quantity' && <input type="text" readOnly={item.readOnly} aria-label={'Unit for ' + item.title}
            value={row.unit} aria-required={item.required || !!row.value} placeholder="Unit" aria-describedby={help} aria-invalid={!!error}
            onChange={e => update({ ...row, unit: e.currentTarget.value })} />}
        </div>}
    {coding && <p className="qp-hint" id={id + '-hint'}>
      {selected && <>Code <bdi>{selected.code}</bdi> · </>}<bdi>{codingScope(coding)}</bdi>
    </p>}
    {item.type === 'quantity' && <p className="qp-hint" id={id + '-hint'}>
      The unit is saved as typed. This preview does not convert units or check unit codes, ranges or precision.
    </p>}
    {error && <p className="qp-error" id={id + '-error'}>{error}</p>}
  </>
}

// The draft omits blank rows. Show where a later answer will actually appear.
function hasInput({ row, children }: View['rows'][number]): boolean {
  return !!row.value || !!row.unit || children.some(child => child.rows.some(hasInput))
}

function containsRequired(view: View): boolean {
  return view.item.required || view.rows.some(row => row.children.some(containsRequired))
}

function Fields({ views, update, remaining, busy, stale }: {
  views: View[], update: (items: Item[]) => void, remaining: number, busy: boolean, stale: boolean
}) {
  const items = views.map(v => v.item)
  const { language } = useContext(Prompts)
  return <div className="qp-fields">
    {views.map(({ item, disabled, conflict, rows }, i) => {
      const { title, type, linkId, issue } = item
      const change = (next: Row[]) => update(replace(items, i, { ...item, rows: next }))
      if (issue) return <div key={linkId} className="qp-notice">
        <strong>{title}</strong><p>Unsupported · {issue}</p>
      </div>
      if (disabled) {
        if (item.hideDisabled && !conflict) return null
        return <div key={linkId} className={conflict ? 'qp-notice' : 'qp-disabled'}>
          <strong>{title}</strong>
          <p>{busy ? 'Checking condition…' : 'Disabled by condition'}</p>
          {conflict && <>
            <p>Restore the condition or clear the earlier answers before exporting.</p>
            <button type="button" className="qp-action" onClick={() => change([blank(item)])}>Clear disabled answers</button>
          </>}
        </div>
      }
      if (type === 'display') return <p key={linkId} className="qp-copy" lang={language}>{title}</p>
      const group = type === 'group'
      const add = group ? 'Add ' + title : 'Add answer'
      const limit = rows.length >= MAX_REPEATS || remaining < newRowSize(item)
      return <fieldset key={linkId} className={group ? 'qp-group' : 'qp-question'}>
        <legend lang={language}>
          {title}{item.required && <span className="qp-star" aria-hidden> *</span>}
          {item.readOnly && <span className="qp-lock"><LockKeyhole size={12} aria-hidden />Read only</span>}
        </legend>
        {item.prefill && <p className="qp-hint">Review the editable initial value from the synthetic launch context.</p>}
        {item.maxLength && <p className="qp-hint">Up to {item.maxLength} characters</p>}
        {item.gated && busy && <p className="qp-hint">Checking condition…</p>}
        {item.gated && stale && <p className="qp-hint">Previous condition. Clear a conflicting answer with Unset.</p>}
        {item.readOnly && (busy || stale) ? <p className="qp-hint">{busy ? 'Checking calculation…' : 'Waiting for valid input.'}</p> :
          rows.map(({ row, children, error }, j) => {
            const edit = (next: Row) => change(replace(item.rows, j, next))
            const position = item.repeats ? rows.slice(0, j).filter(hasInput).length + 1 : 0
            return <div key={j} className={group ? 'qp-section' : 'qp-answer'}>
              {item.repeats && <div className="qp-order">
                <span>{group ? 'Entry' : 'Answer'} {j + 1}
                  {!hasInput(rows[j]) ? ' · Omitted while blank' : position < j + 1 && ' · Draft position ' + position}
                </span>
                {rows.length > 1 && !item.readOnly &&
                  <button type="button" className="qp-action qp-remove" aria-label={`Remove ${title} ${j + 1}`}
                    onClick={() => change(item.rows.filter((_, index) => index !== j))}>
                    <Trash2 size={13} aria-hidden />Remove
                  </button>}
              </div>}
              {group
                ? <Fields views={children} update={next => edit({ ...row, items: next })} remaining={remaining} busy={busy} stale={stale} />
                : <Input item={item} row={row} update={edit} error={error} />}
            </div>
          })}
        {item.repeats && !item.readOnly && (limit ? <p className="qp-hint">Preview limit reached</p> :
          <button type="button" className="qp-action" onClick={() => change([...item.rows, blank(item)])}>
            <Plus size={15} aria-hidden />{add}
          </button>)}
      </fieldset>
    })}
  </div>
}

export function QuestionnairePreview({ questionnaire, release, expressionSource, date, onResponse, prompts = defaults }: Props) {
  const [state, setState] = useState<State>(() => ({
    form: buildForm(questionnaire, release, !!expressionSource), phase: expressionSource ? 'initialize' : undefined
  }))
  const pending = useRef(Promise.resolve())
  const { form, phase, evaluation, error } = state
  const draft = useMemo(() => preview(form), [form])
  const busy = !!phase && !form.issue && !draft.invalid && !draft.unsupported
  const json = expressionSource ? evaluation?.json ?? null : draft.json
  useEffect(() => { onResponse(json) }, [json, onResponse])

  useEffect(() => {
    if (!expressionSource || !busy) return
    let current = true
    // The local service accepts one request at a time. Serialize evaluations
    // and ignore superseded edits both before sending and after the await.
    function accept(next: State) {
      if (current) setState(old => old.form === form && old.phase === phase ? next : old)
    }
    async function evaluate() {
      if (!current || !expressionSource) return
      try {
        const source = expressionRequest(expressionSource, form, phase === 'initialize')
        const reply = await run({ op: 'expressions', source, date })
        if (!current) return
        const result = await applyEvaluation(form, reply, source, date)
        accept({ form: result.form, started: true, evaluation: result })
      } catch (failure) {
        const code = failure instanceof Error ? failure.message : ''
        const hint = code === 'SDC_DISABLED_ANSWER' ? 'Clear any answers the edit would disable or undo the edit.'
          : code === 'SDC_INTEGER_RANGE' ? 'The result exceeds the integer range.'
          : 'Check the local service and retry.'
        accept({ form, started: phase !== 'initialize', error: 'The expression engine stopped. ' + hint })
      }
    }
    const timer = setTimeout(() => {
      pending.current = pending.current.then(evaluate)
    }, phase === 'initialize' ? 0 : 300)
    return () => { current = false; clearTimeout(timer) }
  }, [busy, expressionSource, form, phase, date])

  const update = (items: Item[]) => setState({
    form: { ...form, items }, phase: expressionSource ? 'recalculate' : undefined, started: state.started
  })
  const warning = form.issue || error || (draft.unsupported ? 'Unsupported items prevent response export.' :
    draft.invalid ? 'Resolve the marked answers before exporting.' : null)
  const { answered, questions, gaps } = draft
  const root = form.items.length === 1 && form.items[0]
  const flatten = root && root.type === 'group' && !root.repeats && root.title === form.title
  const marked = flatten ? draft.views[0].rows[0]?.children.some(containsRequired) : draft.views.some(containsRequired)
  const status = warning || (busy ? 'Checking expressions…' : json ? 'In progress' : 'Enter a synthetic answer to start.')

  const language = typeof questionnaire.language === "string" && /^[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8})*$/.test(questionnaire.language)
    ? questionnaire.language : undefined
  return <div className="qp-preview">
    <section className="qp-sheet" aria-label="Questionnaire preview">
      <header>
        <div className="qp-meta">FHIR {release} {form.session && ' · SDC 4.0.0'}</div>
        <h2 lang={language}>{form.session && form.title === 'packet-request' ? 'Packet request' : form.title}</h2>
        <p className="qp-safety" lang={prompts.lang}><FlaskConical size={15} aria-hidden />{prompts.safety}</p>
      </header>
      {!form.items.length && <p className="qp-notice">{form.issue}</p>}
      {!!form.items.length && <form className={flatten ? "qp-flat" : undefined} autoComplete="off" spellCheck={false} onSubmit={e => e.preventDefault()}>
        {marked && <p className="qp-hint" lang={prompts.lang}><span className="qp-star">*</span> {prompts.required}</p>}
        {form.session && !state.started ?
          <p role="status">{error ? 'Initialization failed.' : 'Loading the synthetic expression session…'}</p> :
          <Prompts.Provider value={{ ...prompts, language }}>
            <Fields views={draft.views} update={update} remaining={MAX_ROWS - draft.rows} busy={busy} stale={!!form.session && !evaluation && !busy} />
          </Prompts.Provider>}
      </form>}
    </section>

    <aside className="qp-output" aria-label="Response preview">
      <h3><FileJson2 size={18} aria-hidden />QuestionnaireResponse</h3>
      <div className="qp-body">
        <div className="qp-summary"><strong>{answered} of {questions}</strong> enabled questions answered</div>
        <progress value={answered} max={questions || 1} aria-label="Questions answered" />
        <div role="status" className={warning ? 'qp-notice' : 'qp-status'}>
          {warning && <CircleAlert size={16} aria-hidden />}{status}
        </div>
        {error && <button type="button" className="qp-action"
          onClick={() => setState({ ...state, phase: state.started ? 'recalculate' : 'initialize', error: undefined })}>
          Retry evaluation
        </button>}
        {!!gaps.length && <details>
          <summary>Required items missing ({gaps.length})</summary>
          <ul>{gaps.map((label, i) => <li key={i}>{label}</li>)}</ul>
        </details>}
        {!form.issue && !questionnaire.version && form.canonical &&
          <p className="qp-hint">No business version supplied. The reference is unversioned.</p>}
        {!form.issue && !form.canonical &&
          <p className="qp-hint">Unlinked draft. No canonical URL was supplied. Keep the form and check the conversion report for lost constraints.</p>}
        {evaluation && <details>
          <summary>Expression trace</summary>
          {evaluation.steps.map(step => <div key={step.pointer} className="qp-step">
            {step.role}<code>{step.status}</code>
          </div>)}
          {evaluation.warnings.map(w => <code className="qp-warning" key={w}>{w}</code>)}
        </details>}
        <details>
          <summary>Preview limits</summary>
          <p>Local in-progress draft only. Blank entries are omitted. Missing required items can remain in a draft.</p>
          <p>{form.session
            ? 'This example uses the local SDC engine with its supplied synthetic subject and time. Edit an answer to recalculate.'
            : 'No context or unit codes are inferred. Up to 10 entries per repeat and 256 rows total. Uploaded expressions do not run.'}</p>
        </details>
        {json && <details>
          <summary>View response JSON</summary>
          <pre tabIndex={0} role="region" aria-label="Response JSON">{display(json)}</pre>
        </details>}
        {json && <p className="qp-hint">Synthetic draft only. Keep the form and check for missing answers before review.</p>}
        <button type="button" className="btn primary" disabled={!json} onClick={() => json && download('questionnaire-response.json', json)}>
          <Download size={16} aria-hidden />Download response
        </button>
      </div>
    </aside>
  </div>
}
