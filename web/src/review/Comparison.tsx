import { ArrowRight, Ban, Check, FileQuestion, Link2, ListTree, Unlink, X } from 'lucide-react'
import { changeDecision, isRecorded, type Advice, type Candidate, type Coding, type Decision,
  type Discovery, type Draft, type Question } from './model'
import { Details } from './Shared'

type Props = {
  discovery: Discovery
  question: Question
  candidate?: Candidate
  draft: Draft
  advice?: Advice
  select: (question: Question, candidate?: Candidate) => void
  update: (draft: Draft) => void
}

const reasons: Record<string, string> = {
  DATATYPE_MISMATCH: 'The answer type and RM type differ.',
  OCCURRENCE_MISMATCH: 'Required or repeat bounds differ.',
  CONTEXT_MISMATCH: 'The group structures differ.',
  NO_MAP: 'The codes differ and no ConceptMap was supplied.',
  OTHER_TARGET: 'The ConceptMap points to another code.',
  INCOMPLETE_CODING: 'A complete versioned code is missing.',
  AMBIGUOUS_OR_INCOMPLETE_CODE: 'The question needs a single complete versioned code.',
  NO_SCOPED_ROW: 'No ConceptMap row covers this code and version.',
  VERSION_MISMATCH: 'The coding versions fall outside the supplied evidence.',
  MULTIPLE_ROWS: 'More than one map assertion applies.',
  CONTRADICTORY_ROWS: 'The map contains conflicting assertions.',
  NEGATIVE_ASSERTION: 'The map explicitly denies this association.',
  CONTEXT_REQUIRED: 'The map depends on additional context.',
  WEAKER_RELATION: 'The supplied relationship does not establish equivalence.',
  DIRECT_EQUIVALENCE: 'The ConceptMap asserts equivalence in this direction.',
  EXACT_CODING: 'System, version and code are identical.',
}

function DecisionEditor({ value, edit }: {
  value: Decision; edit: (patch: Partial<Omit<Decision, 'candidateId'>>) => void
}) {
  const approved = value.status === 'approved'
  const rejected = value.status === 'rejected'
  return <div className="sr-stack sr-editor">
    <div className="sr-row">
      <button type="button" className="btn primary" aria-pressed={approved} onClick={() => edit({ status: 'approved' })}>
        {approved ? <Check aria-hidden size={16} /> : <Link2 aria-hidden size={16} />}
        {approved ? 'Connected' : 'Connect'}
      </button>
      <button type="button" className="btn" aria-pressed={rejected} onClick={() => edit({ status: 'rejected' })}>
        <X aria-hidden size={16} />{rejected ? 'Rejected' : 'Reject'}
      </button>
      {value.status !== 'pending' && <button type="button" className="sr-link"
        onClick={() => edit({ status: 'pending' })}>Undo choice</button>}
    </div>
    <small>Connect records an approved reference in the draft. Reject each competing alternative explicitly.</small>
    <div className="sr-fields">
      <label>Rationale
        <input type="text" value={value.rationale} maxLength={512} placeholder="Reason for this choice"
          onChange={e => edit({ rationale: e.target.value })} />
      </label>
      <label>Evidence reference
        <input type="text" value={value.evidence} maxLength={512} placeholder="Definition and location"
          onChange={e => edit({ evidence: e.target.value })} />
      </label>
    </div>
    {value.status !== 'pending' && !isRecorded(value) &&
      <small>Complete both fields with plain text and remove any leading or trailing spaces.</small>}
  </div>
}

function Code({ coding }: { coding?: Coding }) {
  if (!coding) return <small>Missing code</small>
  return <div>
    <code>{coding.code} · {coding.version}</code>
    <small className="sr-block">{coding.system}</small>
  </div>
}

function Pair({ question, candidate, advice, draft, update }: Props & { candidate: Candidate }) {
  const decision = draft.decisions.find(d => d.candidateId === candidate.candidateId)
  const suggestion = advice?.suggestions.find(s => s.candidateId === candidate.candidateId)
  const { source } = question
  const { target, terminology } = candidate
  return <div className="sr-stack sr-pad">
    <div className="sr-pair">
      <div>
        <strong>{source.linkId}</strong>
        <small className="sr-block">{source.type} · {source.required ? 'Required' : 'Optional'}
          {source.repeats ? ' · Repeats' : ' · Single'}</small>
        <Code coding={source.code} />
      </div>
      <ArrowRight aria-hidden size={16} />
      <div>
        <strong>{target.nodeId}</strong>
        <small className="sr-block">{target.rmClass} · {target.occurrences.min}..{target.occurrences.max ?? '*'}</small>
        <Code coding={candidate.binding?.concept} />
      </div>
    </div>
    <code className="sr-path">{target.path}</code>
    {candidate.eligible
      ? <div><strong>{reasons[terminology.reason] ?? terminology.reason}</strong>
          <small className="sr-block">{candidate.binding?.evidence}</small></div>
      : <div className="sr-warning">
          <strong><Ban size={14} aria-hidden /> Blocked</strong>
          {candidate.blockers.map(code => <div key={code}><code>{code}</code> {reasons[code]}</div>)}
        </div>}
    {terminology.provenance && <small>ConceptMap · {terminology.provenance.url} · {terminology.provenance.version}
      {' '}<code>{terminology.provenance.pointer}</code></small>}
    <Details label="Selectors and provenance" data={{ question, candidate }} />
    {suggestion && <div className="sr-note">Local simulation · {suggestion.explanation.replaceAll('-', ' ')}.
      {' '}Review required · {suggestion.uncertainty.replaceAll('-', ' ')}.</div>}
    {decision && <DecisionEditor value={decision} edit={patch =>
      update(changeDecision(draft, candidate.candidateId, patch))} />}
  </div>
}

export function Comparison(props: Props) {
  const { discovery, question, candidate, draft, advice, select } = props
  const choices = discovery.candidates.filter(c => c.questionId === question.questionId)
  const done = new Set(draft.decisions.filter(isRecorded).map(d => d.candidateId))
  const counts = new Map<string, number>()
  for (const c of discovery.candidates) {
    if (done.has(c.candidateId)) counts.set(c.questionId, (counts.get(c.questionId) ?? 0) + 1)
  }
  return <div className="sr-columns">
    <section>
      <h3 className="sr-panel-title"><FileQuestion size={17} aria-hidden />Questionnaire
        <span className="sr-count">{discovery.questions.length}</span></h3>
      <div className="sr-list">
        {discovery.questions.map((q, index) => <button type="button" className="sr-choice" key={q.questionId}
          aria-pressed={q === question} onClick={() => select(q)}>
          <span className="sr-row"><small>Q{index + 1} · {q.source.type}</small>
            <span className={'sr-badge ' + (q.status === 'proposed' ? '' : 'sr-warn')}>{q.status}</span></span>
          <strong>{q.label || q.source.linkId}</strong>
          <span className="sr-row"><code>{q.source.linkId}</code>
            {counts.has(q.questionId) && <small>{counts.get(q.questionId)}/{q.eligibleCount} recorded</small>}</span>
        </button>)}
      </div>
      <div className="sr-pad sr-context">
        <strong>Question context</strong>
        <code>{question.pointer}</code>
        {question.source.groups.map(group => <small key={group.linkId}>
          {group.linkId} · {group.required ? 'Required' : 'Optional'} · {group.repeats ? 'Repeats' : 'Single'}
        </small>)}
        <small>FHIR {discovery.source.fhirVersion} · {discovery.source.version ?? 'Missing version'}</small>
        <small>{discovery.source.url ?? 'Missing canonical URL'}</small>
      </div>
    </section>
    <section>
      <h3 className="sr-panel-title"><ListTree size={17} aria-hidden />Target elements
        <span className="sr-count">{choices.length}</span></h3>
      <div className="sr-list">
        {choices.map(c => {
          const d = draft.decisions.find(row => row.candidateId === c.candidateId)
          return <button type="button" key={c.candidateId} className="sr-choice"
            aria-pressed={c === candidate} onClick={() => select(question, c)}>
            <span className="sr-row">
              <small>{c.target.rmClass} · {c.target.nodeId}</small>
              <span className={'sr-badge ' + (c.eligible ? 'sr-ok' : 'sr-warn')}>{c.eligible ? 'Eligible' : 'Blocked'}</span>
            </span>
            <strong>{c.label || c.target.nodeId}</strong>
            <code>{discovery.templates.find(t => t.sha256 === c.templateSha256)?.templateId}</code>
            <small>{c.terminology.reason} · {c.lexicalScore}/100 word overlap</small>
            {advice?.suggestions.some(s => s.candidateId === c.candidateId) &&
              <span className="sr-badge">Simulation pick</span>}
            {d && d.status !== 'pending' && <span className="sr-row">
              {d.status === 'approved' ? <Link2 size={14} aria-hidden /> : <Unlink size={14} aria-hidden />}
              {d.status === 'approved' ? 'Connected' : 'Rejected'}{!done.has(c.candidateId) && ' · Incomplete'}
            </span>}
          </button>
        })}
      </div>
      <div className="sr-pad sr-context">
        {candidate && <>
          <strong>Element context</strong>
          <code>{candidate.targetPointer}</code>
          {candidate.target.groups.map((group, index) => <small key={index}>
            {group.nodeId} · {group.occurrences.min}..{group.occurrences.max ?? '*'}
          </small>)}
        </>}
        {choices.length === 0 && <p>No indexed elements. Inspect evidence and losses.</p>}
        {advice?.abstentions.includes(question.questionId) && <p>Simulation abstained.</p>}
        <small>Word overlap measures phrasing only. Confirm subject, event, units, repeat scope and missing values.</small>
      </div>
    </section>
    <section>
      <h3 className="sr-panel-title"><Link2 size={17} aria-hidden />Connection review</h3>
      {candidate ? <Pair {...props} candidate={candidate} key={candidate.candidateId} /> :
        <div className="sr-pad"><Details label="Question selector" data={question} /></div>}
    </section>
  </div>
}
