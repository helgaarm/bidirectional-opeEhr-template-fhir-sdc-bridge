import { useState, type FormEvent } from 'react'
import { FileInput } from 'lucide-react'
import { example, readFile } from '../api'
import { Failure } from './Shared'
import type { Definitions } from './model'

export type ActiveFiles = { source?: string; template?: string; mapping?: boolean }

export async function preset(which: 'Equipment' | 'History'): Promise<Definitions> {
  if (which === 'Equipment') {
    const [source, catalog, conceptMap, template] = await Promise.all(
      ['equipment-q', 'catalog', 'concept-map', 'equipment'].map(key => example(key)),
    )
    return { source, catalog, conceptMap, templates: [template] }
  }
  const [source, catalog, personal, family] = await Promise.all(
    ['history-q', 'history-catalog', 'personal', 'family'].map(key => example(key)),
  )
  return { source, catalog, templates: [personal, family] }
}

export function ImportDefinitions({ active, discover }: {
  active: ActiveFiles; discover: (definitions: Definitions) => Promise<void>
}) {
  const [useQuestionnaire, setUseQuestionnaire] = useState(!!(active.mapping && active.source))
  const [useTemplate, setUseTemplate] = useState(!!(active.mapping && active.template))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>()
  const [map, setMap] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const files = new FormData(event.currentTarget)
    const templates = files.getAll('templates') as File[]
    const current = useTemplate && active.template
    setBusy(true)
    setError(undefined)
    try {
      const selected = templates.filter(file => file.name)
      if (selected.length + Number(!!current) > 8) throw new Error('Choose at most eight templates.')
      const input: Definitions = {
        source: useQuestionnaire && active.source ? active.source : await readFile(files.get('form') as File),
        catalog: await readFile(files.get('catalog') as File, 1024 * 1024),
        templates: await Promise.all(selected.map(file => readFile(file))),
      }
      if (current) input.templates.unshift(current)
      if (map) input.conceptMap = await readFile(files.get('map') as File)
      await discover(input)
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return <form className="sr-card sr-stack sr-pad" onSubmit={submit}>
    <h3><FileInput aria-hidden size={17} />Import definitions</h3>
    <p>Choose local UTF-8 JSON files. The catalogue must identify every template by its exact SHA-256.
      Use independently authored synthetic definitions only.</p>
    <fieldset className="sr-fields" disabled={busy}>
      <div className="sr-stack">
        <label>FHIR R4 Questionnaire
          <input type="file" accept=".json,application/json" name="form"
            required={!useQuestionnaire} disabled={useQuestionnaire} />
        </label>
        {active.source && <label className="sr-check">
          <input type="checkbox" checked={useQuestionnaire} onChange={e => setUseQuestionnaire(e.target.checked)} />
          Use current Questionnaire
        </label>}
      </div>
      <div className="sr-stack">
        <label>Web Templates · 1–8
          <input type="file" accept=".json,application/json" name="templates" multiple required={!useTemplate} />
        </label>
        {active.template && <label className="sr-check">
          <input type="checkbox" checked={useTemplate} onChange={e => setUseTemplate(e.target.checked)} />
          Include current Web Template
        </label>}
      </div>
      <label>Semantic catalogue
        <input type="file" accept=".json,application/json" name="catalog" required />
      </label>
      <div className="sr-stack">
        <label className="sr-check">
          <input type="checkbox" checked={map} onChange={e => setMap(e.target.checked)} />
          Include optional R4 ConceptMap
        </label>
        {map && <input type="file" aria-label="ConceptMap" accept=".json,application/json" name="map" required />}
      </div>
    </fieldset>
    <small>256 KiB per definition or ConceptMap · 1 MiB for the catalogue</small>
    {!!error && <Failure error={error} />}
    <div><button className="btn primary" type="submit" disabled={busy}>
      {busy ? 'Discovering…' : 'Discover candidates'}
    </button></div>
  </form>
}
