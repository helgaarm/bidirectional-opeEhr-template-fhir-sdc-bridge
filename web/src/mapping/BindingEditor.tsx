import { useState } from "react"
import { ArrowRight, Link2, Search } from "lucide-react"
import { Mark, Path, RowCard } from "../Mapping"
import type { Row } from "../workspace"
import { changeBinding, edit, endpoint, key, type BindingUse, type Field, type MappingSet, type Route } from "./model"

// Rows are a view only. Binding endpoints come from the Java inspection of
// each document, never a label match or a synthetic conversion manifest.
function row(field: Field): Row {
  const { nodeId, label, type, parentId, sourceLocator, required, repeats } = field
  return {
    id: nodeId, parent: parentId, label, depth: 0, losses: [], projected: false,
    binding: { disposition: "unassigned", pointer: sourceLocator || "" },
    ...(field.graphKind === "form" ? { form: { linkId: nodeId, text: label, type, required, repeats } }
      : { clinicalLabel: label, clinical: { id: nodeId, rmClass: type } }),
  }
}

type Props = {
  set: MappingSet; route: Route; busy: boolean
  change: (next: () => Promise<MappingSet>) => void
}

export function BindingEditor({ set, route, busy, change }: Props) {
  const [filter, search] = useState("")
  const [editing, choose] = useState<BindingUse>()
  const [selection, select] = useState<Field[]>([])
  const [rationale, reason] = useState("")
  const [exclude, omit] = useState(false)
  const [focus, inspect] = useState<Field>()
  const frozen = set.pkg.editingState === "frozen"
  const models = set.inspection.data.models ?? []
  const fields = models.flatMap(m => m.nodes.map(n => ({ ...n, modelAlias: m.alias })))
  const source = selection.filter(n => route.sourceAliases.includes(n.modelAlias))
  const target = selection.filter(n => route.targetAliases.includes(n.modelAlias))
  const needle = filter.trim().toLowerCase()
  const canSave = !busy && !!source.length && !!rationale.trim() && (exclude || !!target.length)
  function load(binding?: BindingUse) {
    const refs = binding ? [...binding.sourceEndpoints, ...binding.targetEndpoints] : []
    const nodes = refs.map(e => fields.find(n => key(n) === key(e))).filter(n => !!n)
    choose(binding)
    select(nodes)
    inspect(nodes[0])
    reason(binding?.rationale ?? "")
    omit(binding?.disposition === "excluded")
  }
  function pick(n: Field) {
    inspect(n)
    const found = selection.some(f => key(n) === key(f))
    select(found ? selection.filter(f => key(f) !== key(n)) : [...selection, n])
  }
  function save(remove = false) {
    const routes = changeBinding(set.revision, route, editing?.id, remove ? undefined : {
      disposition: exclude ? "excluded" : "proposed", sourceEndpoints: source.map(endpoint),
      targetEndpoints: exclude ? [] : target.map(endpoint), rationale: rationale.trim(),
    })
    change(() => edit(set, { routes }))
  }
  function tree(aliases: string[], isForm: boolean) {
    return <section className="ms-tree">
      <div className="model-heading"><Mark fhir={isForm} /><strong>{isForm ? "FHIR" : "openEHR"}</strong></div>
      {aliases.map(alias => {
        const all = fields.filter(f => f.modelAlias === alias)
        const visible = all.filter(f => [f.label, f.nodeId, f.type, f.sourceLocator, f.unit].join(" ").toLowerCase().includes(needle))
        return <div key={alias}>
          <h4>{alias} · {models.find(m => m.alias === alias)?.identity || "Local definition"}</h4>
          {visible.map(field => <div className={"ms-node" + (selection.some(f => key(f) === key(field)) ? " selected" : "")}
            key={key(field)} style={{ paddingLeft: !needle && field.parentId ? "12px" : 0 }}>
            <RowCard row={row(field)} fhir={isForm} selected={selection.some(f => key(f) === key(field))}
              select={() => pick(field)} />
          </div>)}
          {!visible.length && <p>No matching fields</p>}
        </div>
      })}
    </section>
  }
  return <div className="mapping ms-editor">
    <section className="board">
      <div className="tools">
        <label className="search"><Search size={16} /><input type="search" placeholder="Search fields…"
          aria-label="Search mapping fields" value={filter} onChange={e => search(e.target.value)} /></label>
        <span className="spacer" />
        <button className="btn" onClick={() => load()}>Clear selection</button>
      </div>
      <div className="canvas ms-columns">
        {tree(route.sourceAliases, route.direction === "reverse")}
        <ArrowRight size={18} />
        {tree(route.targetAliases, route.direction === "forward")}
      </div>
    </section>
    <aside className="inspector" aria-label="Field inspector">
      <header><Link2 size={18} />{route.bindings.length} bindings</header>
      <div className="inspect-body settings">
        {!!route.bindings.length && <label>Inspect binding
          <select value={editing?.id ?? ""} onChange={e => load(route.bindings.find(b => b.id === e.target.value))}>
            <option value="">Select fields on the board</option>
            {route.bindings.map(b => <option key={b.id} value={b.id}>{b.id} · {b.disposition}</option>)}
          </select>
        </label>}
        <p>{frozen ? "Start a new revision to edit bindings." : "Select one or more fields on each side. Proposals are for review only."}</p>
        {selection.map(f => <button className="ms-picked" key={key(f)} aria-pressed={focus === f} onClick={() => inspect(f)}>
          {f.modelAlias} · {f.label} · {f.type}
        </button>)}
        {focus && <div>
          <Path name="Field ID" value={focus.nodeId} />
          {focus.graphKind === "clinical" && <p>
            {focus.required ? "Required" : focus.required === false ? "Optional" : "Requirement unknown"}
            {focus.repeats ? " · Repeats" : ""}. Check the source for exact bounds.</p>}
          <Path name="Source locator" value={focus.sourceLocator} />
          <Path name="Parent" value={focus.parentId} />
          <Path name="Unit" value={focus.unit} />
        </div>}
        {frozen && editing && <p>{editing.disposition} · {editing.rationale || editing.parametersRef?.id}</p>}
        {!frozen && <>
          <label>Disposition<select value={exclude ? "excluded" : "proposed"} onChange={e => omit(e.target.value === "excluded")}>
            <option value="proposed">Proposed</option><option value="excluded">Exclude source fields</option>
          </select></label>
          <label>Binding rationale<textarea value={rationale} maxLength={2048} rows={2} onChange={e => reason(e.target.value)} /></label>
          <p>Changing a binding removes the route’s executable implementation. Other routes stay unchanged.</p>
          <div className="buttons">
            {editing && <button className="btn" disabled={busy} onClick={() => save(true)}>Remove</button>}
            <button className="btn primary" disabled={!canSave} onClick={() => save()}>Save binding</button>
          </div>
        </>}
      </div>
    </aside>
  </div>
}
