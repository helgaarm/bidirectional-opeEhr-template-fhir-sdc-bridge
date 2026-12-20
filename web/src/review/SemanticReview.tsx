import { useEffect, useState } from 'react'
import { ChevronRight, FlaskConical, Network, RefreshCw } from 'lucide-react'
import { run } from '../api'
import { Comparison } from './Comparison'
import { Decisions } from './Decisions'
import { ImportDefinitions, preset, type ActiveFiles } from './Definitions'
import { Evidence } from './Evidence'
import { DownloadButton, Failure } from './Shared'
import { Verification } from './Verification'
import { isRecorded, startDraft, type Advice, type Candidate, type Definitions, type Discovery,
  type Question } from './model'
import './review.css'

const cases = ['Equipment', 'History', 'Custom'] as const
type Scenario = typeof cases[number]
const views = ['Compare', 'Decisions', 'Verify & export', 'Evidence & losses'] as const
type View = typeof views[number]
type Session = { definitions: Definitions; discovery: Discovery; raw: string }

async function discover(definitions: Definitions): Promise<Session> {
  const reply = await run({ op: 'discover', ...definitions })
  return { definitions, discovery: JSON.parse(reply.result), raw: reply.result }
}

function Workspace({ session, equipment }: { session: Session; equipment: boolean }) {
  const { discovery, definitions, raw } = session
  const { questions, candidates, coverage, templates } = discovery
  const [view, setView] = useState<View>('Compare')
  const [question, setQuestion] = useState(questions[0])
  const [candidate, setCandidate] = useState(candidates.find(c => c.questionId === question?.questionId))
  const [draft, setDraft] = useState(() => startDraft(discovery))
  const [advice, setAdvice] = useState<{ data: Advice; raw: string }>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()

  function select(q: Question, c?: Candidate) {
    setQuestion(q)
    setCandidate(c ?? candidates.find(row => row.questionId === q.questionId))
    setView('Compare')
  }

  async function simulate() {
    setBusy(true)
    setError(undefined)
    try {
      const reply = await run({ op: 'suggest', ...definitions })
      const data: Advice = JSON.parse(reply.result)
      if (data.discoveryId !== discovery.discoveryId) throw new Error('Advice refers to a different discovery.')
      setAdvice({ data, raw: reply.result })
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return <div className="sr-card">
    <div className="sr-toolbar">
      <div className="sr-row">
        <Network size={18} aria-hidden />
        <strong>{coverage.withCodeAndStructureEvidence} of {questions.length} questions with eligible targets</strong>
        <small>{templates.length} {templates.length === 1 ? 'template' : 'templates'}</small>
        <span className={'sr-badge ' + (discovery.status === 'proposed' ? 'sr-ok' : 'sr-warn')}>{discovery.status}</span>
      </div>
      <div className="sr-row">
        {advice
          ? <DownloadButton label="Download advice" name="semantic-advice" raw={advice.raw} />
          : <button type="button" className="btn" disabled={busy} onClick={() => void simulate()}>
              <FlaskConical size={15} aria-hidden />{busy ? 'Simulating…' : 'Simulate advice'}
            </button>}
        <DownloadButton label="Discovery JSON" name="semantic-discovery" raw={raw} />
      </div>
    </div>
    {advice && <div role="status" className="sr-note">
      Local simulation · {advice.data.suggestions.length} suggestions · {advice.data.abstentions.length} abstentions.
      No decisions changed. Every suggestion needs human review.
    </div>}
    {!!error && <Failure error={error} />}
    <div className="sr-nav" role="group" aria-label="Review tools">
      {views.map(name => <button key={name} type="button" aria-pressed={view === name} onClick={() => setView(name)}>
        {name}
        {name === 'Decisions' && <span className="sr-count">{draft.decisions.filter(isRecorded).length}/{draft.decisions.length}</span>}
        {name === 'Evidence & losses' && <span className="sr-count">{discovery.losses.length}</span>}
      </button>)}
    </div>
    {view === 'Compare' && (question
      ? <Comparison {...{ discovery, question, candidate, select, draft }} advice={advice?.data} update={setDraft} />
      : <p className="sr-pad">No questions were indexed. Inspect evidence and losses.</p>)}
    {view === 'Decisions' && <Decisions draft={draft} update={setDraft} discovery={discovery}
      inspect={c => select(questions.find(q => q.questionId === c.questionId)!, c)} />}
    <div hidden={view !== 'Verify & export'}>
      <Verification definitions={definitions} discoveryId={discovery.discoveryId} equipment={equipment} />
    </div>
    {view === 'Evidence & losses' && <Evidence {...session} />}
    {view === 'Compare' && <div className="sr-footer">
      <small>Draft choices stay in memory. Switching cases clears this review.</small>
      <button type="button" className="sr-link" onClick={() => setView('Decisions')}>
        Review decisions <ChevronRight size={15} aria-hidden />
      </button>
    </div>}
  </div>
}

function Case({ scenario, active }: { scenario: Scenario; active: ActiveFiles }) {
  const [session, setSession] = useState<Session>()
  const [error, setError] = useState<unknown>()
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    if (scenario === 'Custom') return
    let cancelled = false
    preset(scenario).then(discover).then(
      next => { if (!cancelled) setSession(next) },
      e => { if (!cancelled) setError(e) },
    )
    return () => { cancelled = true }
  }, [scenario, retry])

  if (session) return <>
    {scenario === 'Custom' && <div>
      <button className="sr-link" type="button" onClick={() => setSession(undefined)}>
        <RefreshCw size={15} aria-hidden />Clear review and import new files
      </button>
    </div>}
    <Workspace session={session} equipment={scenario === 'Equipment'} />
  </>
  if (scenario === 'Custom') return <ImportDefinitions active={active}
    discover={async definitions => setSession(await discover(definitions))} />
  if (error) return <div className="sr-card sr-pad sr-stack">
    <Failure error={error} />
    <div><button className="btn" type="button" onClick={() => {
      setError(undefined)
      setRetry(retry + 1)
    }}>Retry discovery</button></div>
  </div>
  return <p role="status" className="sr-card sr-pad">Discovering {scenario.toLowerCase()} candidates…</p>
}

export function SemanticReview(active: ActiveFiles) {
  const [scenario, setScenario] = useState<Scenario>(active.mapping ? 'Custom' : 'Equipment')
  return <div className="sr-root">
    <div className="sr-heading">
      <div>
        <h1>Semantic review</h1>
        <p>Connect FHIR R4 questions to openEHR elements. Synthetic definitions only. No clinical approval.</p>
      </div>
      <div className="sr-switch" role="group" aria-label="Review case">
        {cases.map(name => <button type="button" key={name} aria-pressed={scenario === name}
          onClick={() => setScenario(name)}>{name}</button>)}
      </div>
    </div>
    <Case key={scenario} scenario={scenario} active={active} />
  </div>
}
