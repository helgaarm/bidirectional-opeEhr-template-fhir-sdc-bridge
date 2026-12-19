import { ArrowRight, ClipboardList } from 'lucide-react'
import { isRecorded, metadataIssue, type Candidate, type Discovery, type Draft } from './model'
import { Details, DownloadButton } from './Shared'

export function Decisions({ discovery, draft, update, inspect }: {
  discovery: Discovery; draft: Draft; update: (draft: Draft) => void; inspect: (c: Candidate) => void
}) {
  const date = discovery.catalog.effectiveFrom
  const issue = metadataIssue(draft, date)
  const raw = JSON.stringify(draft, null, 2) + '\n'
  const recorded = draft.decisions.filter(isRecorded).length
  const complete = !issue && recorded === draft.decisions.length
  return <div className="sr-halves">
    <section className="sr-stack sr-pad">
      <h3><ClipboardList size={17} aria-hidden />Decision file</h3>
      <p>Record one choice, rationale and evidence reference per eligible pair. A mapping requires one
        connection per question in the same template.</p>
      <div className="sr-fields">
        <label>Rule set ID<input type="text" maxLength={96} value={draft.id} placeholder="inspection-review"
          onChange={e => update({ ...draft, id: e.target.value })} /></label>
        <label>Version<input type="text" value={draft.version} maxLength={29} placeholder="1.0.0"
          onChange={e => update({ ...draft, version: e.target.value })} /></label>
        <label>Reviewer ID<input type="text" maxLength={96} value={draft.reviewer} placeholder="Reviewer identifier"
          onChange={e => update({ ...draft, reviewer: e.target.value })} /></label>
        <label>Review date<input type="date" min={date} value={draft.reviewedAt}
          onChange={e => update({ ...draft, reviewedAt: e.target.value })} /></label>
      </div>
      {issue && <small>{issue}</small>}
      <div><DownloadButton label={complete ? 'Download decisions' : 'Download draft'} primary
        name={complete ? 'semantic-decisions' : 'semantic-draft'} raw={raw} /></div>
      <p>{complete ? 'Have the review process check these exact bytes and supply its trusted digest separately.'
        : 'An incomplete draft cannot pass verification.'} Changes live in this tab until you switch cases or reload.</p>
      <Details label="Decision JSON" data={raw} />
    </section>
    <section>
      <h3 className="sr-panel-title">Decisions recorded <span className="sr-count">{recorded} / {draft.decisions.length}</span></h3>
      {discovery.questions.some(q => q.eligibleCount === 0) &&
        <p className="sr-warning">Some questions have no eligible choices. Export is blocked.</p>}
      {draft.decisions.length === 0 && <p className="sr-pad">No eligible candidates to review.</p>}
      <div className="sr-list">
        {draft.decisions.map(d => {
          const c = discovery.candidates.find(item => item.candidateId === d.candidateId)!
          const q = discovery.questions.find(item => item.questionId === c.questionId)!
          return <button type="button" key={d.candidateId} className="sr-choice" onClick={() => inspect(c)}>
            <span className="sr-row"><span className={'sr-badge ' + (isRecorded(d) ? 'sr-ok' : '')}>{d.status}</span>
              {d.status !== 'pending' && !isRecorded(d) && <small>Incomplete</small>}</span>
            <strong>{q.label || q.source.linkId} <ArrowRight size={13} aria-hidden /> {c.label || c.target.nodeId}</strong>
            <code>{discovery.templates.find(t => t.sha256 === c.templateSha256)?.templateId} · {c.target.nodeId}</code>
            {d.rationale && <span>{d.rationale}</span>}
            {d.evidence && <small>{d.evidence}</small>}
          </button>
        })}
      </div>
    </section>
  </div>
}
