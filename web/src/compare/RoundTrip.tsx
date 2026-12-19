import { useState } from 'react'
import { ArrowRight, ArrowRightLeft, Download, Info, ListFilter, Search } from 'lucide-react'
import { download, run } from '../api'
import { requireConversionWarning } from '../results'
import { compare, returnCommand, type Comparison, type Difference, type Pair, type Trip } from './compare'
import './round-trip.css'

const formats: Record<string, string> = {
  wt: 'Web Template 2.3', adl14: 'ADL 1.4', adl2: 'ADL 2', oet: 'OET', opt14: 'OPT XML v1', opt2: 'OPT 2',
}

type Outcome = { result: string, target: string, comparison?: Comparison }

export function RoundTrip(trip: Trip) {
  // The run identity binds the input hashes, release and options. Discard even an
  // in-flight comparison if its originating conversion leaves this view.
  const id = trip.result ? JSON.parse(trip.result).report?.id : ''
  return <Session key={id} {...trip} />
}

function Session(trip: Trip) {
  const [pending, setPending] = useState(false)
  const [outcome, setOutcome] = useState<Outcome>()
  const [error, setError] = useState('')
  const form = trip.format === 'fhir'
  const command = returnCommand(trip)
  const questionnaire = 'Questionnaire ' + (trip.format === 'wt' ? '4.0.1' : trip.release)
  const opt = 'Draft OPT XML v1'
  const route = form ? [questionnaire, opt, questionnaire] : [formats[trip.format], questionnaire, opt]

  async function start() {
    if (!command || pending) return
    setPending(true)
    setOutcome(undefined)
    setError('')
    try {
      const reply = await run(command)
      requireConversionWarning(JSON.parse(reply.result).report?.operationOutcome)
      setOutcome(reply)
      if (!reply.target) {
        setError('The return conversion was blocked. Review the return report for losses and exclusions.')
        return
      }
      try {
        const comparison = await compare(trip, reply)
        setOutcome({ ...reply, comparison })
      } catch {
        setError('A draft returned, but the browser could not verify the files, numeric tokens or unique node links. Comparison withheld.')
      }
    } catch {
      setError('The local bridge could not convert the draft back. Check the selected release, reader availability and input limits.')
    } finally {
      setPending(false)
    }
  }

  return <section className="rt-view" aria-label="Round-trip comparison">
    <div className="rt-panel rt-head">
      <div>
        <h2 className="rt-heading">Round-trip comparison</h2>
        <div className="rt-route">
          {route[0]} <ArrowRight size={15} /> {route[1]} <ArrowRight size={15} /> {route[2]}
        </div>
        <p>Only the first draft goes into a fresh conversion. The original and preservation data stay out of the return request.</p>
      </div>
      <button type="button" className="btn primary" onClick={start} disabled={!command || pending}>
        <ArrowRightLeft size={16} /> {pending ? 'Converting back…' : 'Run round trip'}
      </button>
    </div>
    <div className="rt-note">
      <Info size={17} />
      <div>
        {!trip.target && <p>There is no draft to convert back. Run a conversion that produces a target first.</p>}
        {form && !trip.formats && <p>OPT readback is unavailable. Start the local workbench with <code>--formats</code> to convert OPT XML back to a Questionnaire.</p>}
        {form
          ? 'Compares the original and returned Questionnaire items, including changes in field presence.'
          : 'Compares the imported clinical graph with the writer’s OPT proposal. The XML is not read back.'}
        {' '}Alignment does not establish clinical equivalence. Behaviour and rendering are untested.
      </div>
    </div>
    {pending && <span role="status">Running the local return conversion…</span>}
    {error && <p className="rt-error" role="alert">{error}</p>}
    {outcome && <div className="rt-actions">
      {outcome.comparison && <button className="btn" type="button"
        onClick={() => download('round-trip-differences.json', JSON.stringify(outcome.comparison, null, 2))}>
        <Download size={15} /> Differences JSON
      </button>}
      {outcome.target && <button className="btn" type="button"
        onClick={() => download(form ? 'returned-questionnaire.json' : 'returned-draft.opt', outcome.target)}>
        <Download size={15} /> {form ? 'Returned Questionnaire' : 'Returned OPT'}
      </button>}
      <button className="btn" type="button" onClick={() => download('return-conversion.json', outcome.result)}>
        <Download size={15} /> Return report
      </button>
    </div>}
    {outcome?.comparison && <Browser comparison={outcome.comparison} format={trip.format} />}
  </section>
}

function Browser({ comparison, format }: { comparison: Comparison, format: string }) {
  const [filter, setFilter] = useState('')
  const [query, setQuery] = useState('')
  const [selection, setSelection] = useState(0)
  const { pairs, counts, metadata } = comparison
  const document: Pair = {
    source: null, returned: null, status: metadata.length ? 'changed' : 'unchanged', differences: metadata,
  }
  const rows = [...pairs, document]
  const needle = query.trim().toLowerCase()
  const visible = rows.map((row, index) => ({ row, index })).filter(({ row }) => {
    if (filter && row.status !== filter) return false
    return !needle || [row.source?.label, row.returned?.label, row.source?.id, row.returned?.id,
      row.source?.pointer, row.returned?.pointer, row.source?.type, row.returned?.type, row.via, row === document && 'Document metadata',
      ...row.differences.flatMap(change => [change.field, change.dimension])]
      .some(text => text && text.toLowerCase().includes(needle))
  })
  const current = visible.find(r => r.index === selection) || visible[0]
  const selected = current?.row
  const title = (row: Pair) => row.source?.label || row.returned?.label || 'Document metadata'

  return <>
    <div role="status" className="rt-counts rt-panel">
      <div>Aligned nodes <strong>{counts.aligned} / {counts.source}</strong></div>
      <div>Source only <strong>{counts.sourceOnly}</strong></div>
      <div>Return only <strong>{counts.returnOnly}</strong></div>
      <div>Field differences <strong>{rows.reduce((n, row) => n + row.differences.length, 0)}</strong></div>
    </div>
    <div className="rt-browser rt-panel">
      <div className="rt-rail">
        <label className="rt-control"><Search size={16} />
          <input type="search" placeholder="Find node, ID or field" aria-label="Find node, ID or field"
            value={query} onChange={event => setQuery(event.target.value)} />
        </label>
        <label className="rt-control"><ListFilter size={16} />
          <select value={filter} aria-label="Filter comparison" onChange={event => setFilter(event.target.value)}>
            <option value="">All nodes and metadata</option>
            <option value="changed">Changed</option>
            <option value="unchanged">Unchanged</option>
            <option value="source only">Source only</option>
            <option value="return only">Return only</option>
          </select>
        </label>
        <div className="rt-list">
          {visible.map(({ row, index }) => <button key={index} type="button"
            aria-pressed={current.index === index} onClick={() => setSelection(index)}>
            <span>{title(row)}</span>
            <small>{row.status} · {row.differences.length} {row.differences.length === 1 ? 'field' : 'fields'}
              {row !== document && ' · ' + (row.source || row.returned)?.type}</small>
          </button>)}
          {!visible.length && <p role="status">No entries match.</p>}
        </div>
      </div>
      {selected && <div className="rt-detail">
        <h3 className="rt-heading">{title(selected)}</h3>
        {selected.via && <p>Linked by {format === 'fhir' ? 'OPT path' : 'linkId'} <code>{selected.via}</code></p>}
        {selected !== document && <div className="rt-locations">
          {[selected.source, selected.returned].map((location, i) => <div key={i}>
            <strong>{i ? 'Returned' : 'Original'}{location && ' · ' + location.type}</strong>
            {location ? <><code>{location.pointer}</code><code>{location.id}</code></> : 'No linked node'}
          </div>)}
        </div>}
        {selected.differences.length
          ? <Fields differences={selected.differences} />
          : <p>No differences in the compared fields.</p>}
      </div>}
    </div>
    <details className="rt-method rt-panel">
      <summary>How to read the comparison</summary>
      <p>The two manifests connect nodes through {format === 'fhir'
        ? 'the exact OPT path. The values come from Questionnaire JSON. An omitted flag and an explicit false are different here.'
        : 'the intermediate linkId. Each projected ELEMENT is linked to the returned value’s owner. The clinical comparison excludes preserved constructs, source references and fields outside the normalized graph and selected metadata.'}</p>
      {format === 'wt' && <p><code>answerOccurrences</code> compares Web Template counts with the proposed ELEMENT counts. The separate value node has its own <code>occurrences</code> inside each ELEMENT.</p>}
      <p>Source-only and return-only nodes have no manifest match. Their fields and document metadata contribute to the difference count. Array order matters. Values in the JSON download are JSON text, with null marking an absent field.</p>
      <p>Review both conversion reports for intermediate losses. Definitions, report text and downloads may contain sensitive information. Use synthetic data only.</p>
    </details>
  </>
}

function Fields({ differences }: { differences: Difference[] }) {
  const value = (text: string | null) => text === null ? <em>Absent</em> : <code>{text}</code>
  return <table className="rt-fields">
    <thead><tr><th scope="col">Field</th><th scope="col">Original</th><th scope="col">Returned</th></tr></thead>
    <tbody>{differences.map(d => <tr key={d.field}>
      <th scope="row">{d.field}<small>{d.dimension}</small></th>
      <td>{value(d.before)}</td><td>{value(d.after)}</td>
    </tr>)}</tbody>
  </table>
}
