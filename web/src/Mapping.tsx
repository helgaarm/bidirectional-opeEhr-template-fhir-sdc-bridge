import { useRef, useState, type ReactNode } from "react"
import {
  AlignLeft, ArrowRight, Box, Boxes, ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown,
  CircleDashed, Download, Folder, FolderTree, Hash, Info, Link2, List,
  ListFilter, Minus, PencilLine, Ruler, Search, Settings2, ToggleLeft, TriangleAlert, Type, X,
} from "lucide-react"
import { download } from "./api"
import { CopyButton } from "./panels"
import { cardinality, formats, releases, type Row, type Conversion } from "./workspace"
import "./mapping.css"

export function Mark({ fhir }: { fhir: boolean }) {
  return fhir ? <svg width="22" height="23" viewBox="0 0 24 26" aria-hidden>
    <path fill="#ee693a" d="M11 0c2 7-8 9-8 16a9 9 0 0 0 18 0c0-4-2-8-4-9 0 3-1 4-2 5 1-6-1-10-4-12Z" />
    <path fill="#ffb447" d="M11 10c-1 5-5 6-5 10a6 6 0 0 0 12-1c0-2-1-3-2-4 0 2-1 3-2 3 0-3 0-6-3-8Z"/>
    <path fill="white" d="M12 18c0 2-3 3-3 5 0 3 6 3 6 0 0-1-2-3-3-5Z"/>
  </svg> : <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden>
    <path fill="#2966b1" d="m1 16 11-6 11 6-11 6z" />
    <path fill="white" d="m1 13 11-6 11 6-11 6z" />
    <path fill="#3989db" d="m1 11 11-6 11 6-11 6z"/>
    <path fill="white" d="m1 8 11-6 11 6-11 6z"/>
    <path fill="#51afed" d="m1 6 11-6 11 6-11 6z"/>
  </svg>
}

function Column({ w, fhir }: { w: Conversion; fhir: boolean }) {
  const name = fhir ? releases[w.release] : w.format === "fhir" ? "Draft OPT" :
    w.format === "wt" ? "Web Template " + w.report.source.version : formats[w.format]
  return <div className="model-heading">
    <Mark fhir={fhir} /><strong>{fhir ? "FHIR Questionnaire" : "openEHR"}</strong><span>{name}</span>
  </div>
}

function glyph(type: string) {
  if (type === "COMPOSITION") return [Boxes, "blue"] as const
  if (type === "group") return [Folder, "blue"] as const
  if (type === "DV_QUANTITY" || type === "quantity") return [Ruler, "mint"] as const
  if (type === "DV_BOOLEAN" || type === "boolean") return [ToggleLeft, "lilac"] as const
  if (["DV_COUNT", "integer", "decimal"].includes(type)) return [Hash, "mint"] as const
  if (["DV_TEXT", "text", "string"].includes(type)) return [AlignLeft, "gold"] as const
  if (["DV_CODED_TEXT", "coding", "choice"].includes(type)) return [List, "lavender"] as const
  if (type.startsWith("DV_")) return [Type, "gold"] as const
  return [Box, "blue"] as const
}

export function RowCard({ row, fhir, select, selected }: {
  row: Row; fhir: boolean; select: () => void; selected: boolean
}) {
  const type = fhir ? row.form?.type : row.clinical?.rmClass
  const label = fhir ? row.form?.text : row.clinicalLabel
  const [Icon, color] = glyph(type || "")
  if (!type) return <button className="unpaired" onClick={select}>
    <CircleDashed size={16} />{row.projected ? "No field" : "Metadata only"}
  </button>
  const count = fhir ? (row.form?.required ? "1" : "0") + ".." + (row.form?.repeats ? "*" : "1")
    : cardinality((row.owner || row.clinical)?.occurrences)
  return <button className="node" onClick={select} aria-pressed={selected}
    aria-label={(fhir ? "FHIR " : "openEHR ") + (label || row.label)}>
    <span className={"symbol " + color}><Icon size={17} strokeWidth={1.85} /></span>
    <span className="node-text"><strong title={label || row.label}>{label || row.label}</strong>
      <code>{type}</code></span>
    <span className="cardinality" title={fhir ? "Required and repeats flags" : row.owner ? "ELEMENT occurrences" : "Occurrences"}>{count}</span>
  </button>
}

type Change = { from: string; to: string | null; rationale: string }
function ChangeEditor({ row, w, changes, save, close }: {
  row: Row; w: Conversion; changes: Change[]; save: (value: Change[]) => void; close: () => void
}) {
  const previous = changes.find(c => c.from === row.id)
  const [to, select] = useState(previous ? previous.to || "" : row.projected ? row.id : "")
  const [why, reason] = useState(previous?.rationale || "")
  const remaining = changes.filter(c => c !== previous)
  return <form className="settings" onSubmit={e => {
    e.preventDefault()
    if (why.trim()) save([...remaining, { from: row.id, to: to || null, rationale: why.trim() }])
  }}>
    <p>Record a proposal for {row.label}. The converted model and verified manifest stay unchanged.</p>
    <label>Proposed target<select value={to} onChange={e => select(e.target.value)}>
      <option value="">Leave unassigned</option>
      {w.rows.filter(r => r.projected).map(r => <option key={r.id} value={r.id}>
        {r.label} · {w.format === "fhir" ? r.clinical?.path : r.form?.linkId}
      </option>)}
    </select></label>
    <label>Proposed rule or reason<textarea required maxLength={500} rows={4} value={why}
      onChange={e => reason(e.target.value)} /></label>
    <div className="buttons">
      {previous && <button className="btn" type="button" onClick={() => save(remaining)}>Remove</button>}
      <button type="button" className="btn" onClick={close}>Cancel</button>
      <button className="btn primary" disabled={!why.trim()}>Save proposal</button>
    </div>
  </form>
}

export function Path({ name, value }: { name: string; value?: string }) {
  return value === undefined ? null : <div className="path">
    <div>{name}<CopyButton name={name} text={value} /></div>
    <code>{value || "/"}</code>
  </div>
}

function Pair({ title, children }: { title: string; children: ReactNode }) {
  return <div className="attribute"><dt>{title}</dt><dd>{children}</dd></div>
}

function Inspector({ row, w, report, changes, edit }: {
  row: Row; w: Conversion; report: () => void; changes: Change[]; edit: () => void
}) {
  const { clinical: c, form: f, losses } = row
  const units = c?.quantity?.units || []
  const proposed = changes.find(v => v.from === row.id)
  const warning = !row.projected ? "This item has no projected target. Its details remain in the conversion evidence."
    : losses.some(l => l.code === "QUANTITY_CONSTRAINTS_NOT_EXPORTED")
      ? "The Questionnaire does not enforce the source unit, range or precision."
      : losses.some(l => l.code === "WT_OCCURRENCE_NOT_VALUE_EXISTENCE")
        ? "An openEHR occurrence does not establish a required answer."
        : losses.length ? "Some source details cannot be carried across. Review the findings below." : ""
  const reverse = w.format === "fhir"
  return <>
    <header><Settings2 size={18} />Mapping details</header>
    <div className="inspect-body">
      <div className="focus-data">
        <div className="bar"><h2>{row.label}</h2>
          {!!w.target && <button className="icon" title="Propose a change" aria-label="Propose a change" onClick={edit}><PencilLine size={16} /></button>}
        </div>
        <span className={"state " + (row.projected ? "" : "unmapped")}>
          {row.projected ? <Link2 size={13}/> : <CircleDashed size={13}/>}
          {row.projected ? "Projected" : "Metadata only"}
        </span>
        <span className="review-label">{losses.length ? losses.length + (losses.length === 1 ? " finding" : " findings") : "Review required"}</span>
        {proposed && <button className="proposed" onClick={edit}>Proposed → {w.rows.find(r => r.id === proposed.to)?.label || "Unassigned"}</button>}
      </div>
      {[reverse, !reverse].map(fhir => <section key={String(fhir)}>
        <h3><Mark fhir={fhir} />{fhir ? "FHIR" : "openEHR"} <small>{fhir === reverse ? "Source" : "Target"}</small></h3>
        {fhir ? f ? <dl>
          <Pair title="Item type"><code>{f.type}</code></Pair>
          <Pair title="Required">{f.required ? "Yes" : "No"}</Pair>
          <Pair title="Repeats">{f.repeats ? "Yes" : "No"}</Pair>
          {f.readOnly && <Pair title="Read only">Yes</Pair>}
          {f.maxLength !== undefined && <Pair title="Max length">{f.maxLength}</Pair>}
          {f.enableWhen && <Pair title="Conditions">{f.enableWhen.length}</Pair>}
          {f.answerOption && <Pair title="Options">{f.answerOption.length}</Pair>}
          {f.answerValueSet && <Pair title="Value set">{f.answerValueSet}</Pair>}
          {f.code?.map((code, i) => <Pair title="Code" key={i}>{[code.system, code.version, code.code, code.display].filter(Boolean).join(" · ")}</Pair>)}
        </dl> : <p>No Questionnaire item.</p> : c ? <dl>
          <Pair title="RM type"><code>{c.rmClass}</code></Pair>
          {c.nodeId && <Pair title="Node ID"><code>{c.nodeId}</code></Pair>}
          {row.owner && <Pair title="ELEMENT occurrences"><code>{cardinality(row.owner.occurrences)}</code></Pair>}
          {c.occurrences && <Pair title={row.owner ? "Value occurrences" : "Occurrences"}><code>{cardinality(c.occurrences)}</code></Pair>}
          {c.existence && <Pair title={row.owner ? "Value existence" : "Existence"}><code>{cardinality(c.existence)}</code></Pair>}
          {units.map((unit, i) => <div key={i}>
            <Pair title="Unit"><code>{unit.symbol}</code></Pair>
            {unit.range && <Pair title="Range"><code>{unit.range.min?.inclusive ? "[" : "("}
              {unit.range.min?.value ?? "−∞"}, {unit.range.max?.value ?? "∞"}{unit.range.max?.inclusive ? "]" : ")"}</code></Pair>}
            {unit.precision && <Pair title="Precision"><code>{cardinality(unit.precision)}</code></Pair>}
          </div>)}
        </dl> : <p>No clinical node.</p>}
      </section>)}
      {warning && <div className="notice">
        <TriangleAlert size={16} /><div><strong>Review needed</strong><p>{warning}</p>
          <button onClick={report}>View report <ArrowRight size={13} /></button></div>
      </div>}
      <section className="paths">
        <h3>Identifiers &amp; paths</h3>
        <Path name="FHIR linkId" value={f?.linkId} />
        <Path name="Archetype" value={row.archetype} />
        <Path name="openEHR path" value={c?.path} />
        <Path name="Source pointer" value={row.binding.pointer} />
        <Path name="Policy" value={w.report.mappingPolicy.id + " " + w.report.mappingPolicy.version} />
      </section>
      {losses.length > 0 && <section className="codes"><h3>Findings</h3>
        {losses.map((issue, i) => <code key={i}>{issue.code}</code>)}
      </section>}
      <p className="disclaimer"><Info size={15} />Clinical equivalence has not been assessed.</p>
    </div>
  </>
}

export function Mapping({ w, report, configure }: { w: Conversion; report: () => void; configure: () => void }) {
  const { rows } = w
  const reverse = w.format === "fhir"
  const [selected, select] = useState(rows.find(r => r.clinical?.rmClass === "DV_QUANTITY") || rows[0])
  const [query, type] = useState("")
  const [filter, set] = useState("all")
  const [closed, collapse] = useState(new Set<string>())
  const [changes, save] = useState<Change[]>([])
  const editor = useRef<HTMLDialogElement>(null)
  const detail = useRef<HTMLElement>(null)
  const parents = new Set(rows.map(r => r.parent))
  const folded = new Set(closed)
  const filtered = query.trim() !== "" || filter !== "all"
  const visible = rows.filter(r => {
    if (!filtered && folded.has(r.parent || "")) {
      folded.add(r.id)
      return false
    }
    if (filter === "projected" && !r.projected || filter === "missing" && r.projected ||
        filter === "findings" && !r.losses.length || filter === "changed" && !changes.some(c => c.from === r.id)) return false
    return [r.label, r.clinical?.rmClass, r.form?.linkId, r.form?.type, r.clinical?.nodeId, r.clinical?.path]
      .join(" ").toLowerCase().includes(query.trim().toLowerCase())
  })
  const chosen = visible.includes(selected) ? selected : visible[0]
  function toggle(id: string) {
    const changed = new Set(closed)
    if (!changed.delete(id)) changed.add(id)
    collapse(changed)
  }
  function pick(row: Row) {
    select(row)
    detail.current?.scrollTo(0, 0)
    if (window.innerWidth <= 980) detail.current?.scrollIntoView({ block: "start" })
  }
  function exportDraft() {
    const proposals = changes.map(c => {
      const item = rows.find(r => r.id === c.from)!
      const to = rows.find(r => r.id === c.to)
      return { source: item.binding, proposedTarget: !to ? null : reverse ? to.clinical?.path : to.form?.linkId,
        rationale: c.rationale, status: "pending" }
    })
    download("mapping-proposals.json", JSON.stringify({
      schemaVersion: "1.0", scope: "review-only", conversionId: w.report.id, source: w.report.source,
      targetSha256: w.targetHash, policy: w.report.mappingPolicy, proposals,
    }, null, 2))
  }
  const counts = w.report.coverage.structural
  return <div className="mapping">
    <section className="board" aria-label="Structural mapping">
      <div className="tools">
        <label className="search"><Search size={16} /><input type="search" aria-label="Search elements"
          placeholder="Search elements…" value={query} onChange={e => type(e.target.value)} /></label>
        <label className="filter"><ListFilter size={16} />
          <select aria-label="Filter mappings" value={filter} onChange={e => set(e.target.value)}>
            <option value="all">All elements</option><option value="projected">Projected</option>
            <option value="missing">Metadata only</option><option value="findings">With findings</option>
            <option value="changed">Proposals</option>
          </select><ChevronDown size={14} />
        </label>
        <button className="icon" disabled={filtered} title={closed.size ? "Expand all" : "Collapse all"}
          aria-label={closed.size ? "Expand all" : "Collapse all"}
          onClick={() => collapse(closed.size ? new Set() : new Set(rows.filter(r => parents.has(r.id)).map(r => r.id)))}>
          {closed.size ? <ChevronsUpDown size={17} /> : <ChevronsDownUp size={17} />}
        </button>
        <span className="spacer" />
        {changes.length > 0 && <button className="proposed" onClick={exportDraft}><Download size={14} />Proposals ({changes.length})</button>}
        <button className="mode" onClick={configure}>{w.mode === "extended" ? "Extended" : "Strict"} mode <ChevronDown size={14} /></button>
      </div>
      <div className="canvas">
        <header className="columns"><Column w={w} fhir={reverse} /><ArrowRight size={18} /><Column w={w} fhir={!reverse} /></header>
        <div className="tree">
          {visible.map(row => {
            const selected = row === chosen
            const hasProposal = changes.some(c => c.from === row.id)
            const group = parents.has(row.id) && !filtered
            const indented = !filtered && row.depth > 0
            const target = row.projected
            return <div className={"columns node-row" + (selected ? " selected" : "") + (target ? "" : " missing")}
              key={row.id} style={{ "--level": filtered ? 0 : Math.min(row.depth, 4) } as React.CSSProperties}>
              <div className={"branch" + (indented ? " indented" : "")}>
                {group && <button className="fold" onClick={() => toggle(row.id)}
                  aria-label={(closed.has(row.id) ? "Expand " : "Collapse ") + row.label} aria-expanded={!closed.has(row.id)}>
                  {closed.has(row.id) ? <ChevronRight size={15} /> : <ChevronDown size={15} />}
                </button>}
                <RowCard row={row} fhir={reverse} selected={selected} select={() => pick(row)} />
              </div>
              <button className={"connector" + (hasProposal ? " changed" : "")} onClick={() => pick(row)}
                title={target ? "Structural projection only" : "No projected item"} aria-label={"Inspect " + row.label}>
                <i /><span>{hasProposal ? <PencilLine size={12} /> : target ? <Link2 size={14} /> : <Minus size={13} />}</span><i />
              </button>
              <div className="destination-node">
                <RowCard row={row} fhir={!reverse} selected={selected} select={() => pick(row)} />
              </div>
            </div>
          })}
          {!visible.length && <div className="empty-map"><FolderTree size={25} />No matching elements
            <button className="btn" onClick={() => { type(""); set("all"); collapse(new Set()) }}>Clear filters</button>
          </div>}
        </div>
      </div>
      <footer><span><Link2 size={15} />{counts.projected} projected</span><span><CircleDashed size={14}/>{counts.metadataOnly} metadata only</span>
        <span>{filtered ? visible.length + " visible" : counts.total + " source elements"}</span></footer>
    </section>
    <aside className="inspector" aria-label="Mapping details" ref={detail}>
      {chosen ? <Inspector key={chosen.id} row={chosen} w={w} report={report} changes={changes}
        edit={() => editor.current?.showModal()} /> : <header>Mapping details</header>}
    </aside>
    {chosen && <dialog ref={editor} aria-label="Propose a change">
      <div className="dialog-head"><h2>Propose a change</h2>
        <button className="icon" aria-label="Close" onClick={() => editor.current?.close()}><X size={18} /></button></div>
      <div className="dialog-body">
        <ChangeEditor key={chosen.id + JSON.stringify(changes)} w={w} row={chosen} changes={changes}
          save={next => { save(next); editor.current?.close() }} close={() => editor.current?.close()} />
      </div>
    </dialog>}
  </div>
}
