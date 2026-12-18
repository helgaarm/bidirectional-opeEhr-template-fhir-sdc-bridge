import { Files, ListChecks } from 'lucide-react'
import type { Definitions, Discovery } from './model'
import { Details, DownloadButton } from './Shared'

export function Evidence({ discovery, definitions, raw }: {
  discovery: Discovery; definitions: Definitions; raw: string
}) {
  const { source, catalog, coverage, templates, losses } = discovery
  const inputs = [
    ['R4 Questionnaire', definitions.source],
    ['Catalogue', definitions.catalog],
    ...definitions.templates.map((template, i) => ['Web Template ' + (i + 1), template]),
  ]
  if (definitions.conceptMap) inputs.push(['ConceptMap', definitions.conceptMap])
  return <div className="sr-halves">
    <section className="sr-pad sr-stack">
      <h3><Files size={17} aria-hidden />Definitions and provenance</h3>
      <p>FHIR {source.fhirVersion} · {source.url ?? 'Missing canonical'} · {source.version ?? 'Missing version'}</p>
      <p>Catalogue · {catalog.id} · {catalog.version} · {catalog.author} · Effective {catalog.effectiveFrom}</p>
      {templates.map(t => <p key={t.sha256}>Web Template {t.webTemplateVersion} · {t.templateId}</p>)}
      <div>Discovery ID · {discovery.engineVersion}<code className="sr-block">{discovery.discoveryId}</code></div>
      <Details label="Definition and model digests" data={{ source, catalog, templates,
        conceptMapSha256: discovery.conceptMapSha256 }} />
      {inputs.map(([label, data]) => <Details key={label} label={label + ' JSON'} data={data} />)}
      <div><DownloadButton label="Download discovery" name="semantic-discovery" raw={raw} /></div>
      {definitions.conceptMap && <div>
        <DownloadButton label="Download ConceptMap" name="supplied-concept-map" raw={definitions.conceptMap} />
      </div>}
    </section>
    <section className="sr-pad sr-stack">
      <h3><ListChecks size={17} aria-hidden />Coverage</h3>
      <p>Of {coverage.questions} questions, {coverage.withCompatibleStructure} have matching structure,
        {' '}{coverage.passingIndexChecks} pass index checks and {coverage.withCodeAndStructureEvidence} have
        both code and structure evidence.</p>
      <p>{coverage.templatesCoveringAllQuestions.length} of {templates.length} templates cover every question.
        Clinical equivalence remains unassessed.</p>
      <h3>Losses and outstanding checks <span className="sr-count">{losses.length}</span></h3>
      <div className="sr-list">
        {losses.map((loss, index) => <div className="sr-loss" key={index}>
          <code>{loss.code}</code>
          <small className="sr-block">{templates.find(t => t.sha256 === loss.templateSha256)?.templateId
            ?? loss.document} {loss.pointer || '/'}</small>
        </div>)}
      </div>
    </section>
  </div>
}
