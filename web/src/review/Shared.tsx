import { Download, TriangleAlert } from 'lucide-react'
import { download } from '../api'

const remedies: Record<string, string> = {
  UNTRUSTED_REVIEW: 'The digest does not match this file. Check both with the independent reviewer.',
  STALE_REVIEW: 'The discovery changed. Restore the original definitions or request a fresh review.',
  INCOMPLETE_REVIEW: 'Record a decision for every eligible alternative.',
  INVALID_REVIEW: 'Supply a completed decision file with reviewer, date, rationale and evidence.',
  INACTIVE_CATALOG: 'The review predates the catalogue. Check the effective date.',
  TEMPLATE_LOCK_MISMATCH: 'The template bytes differ from the catalogue lock. Check the original file.',
  TEMPLATE_COUNT: 'Supply each Web Template named by the catalogue exactly once.',
  INVALID_CATALOG: 'Check the catalogue version, template identities and path bindings.',
  INVALID_CONCEPT_MAP: 'Check that the map uses the supported R4 question-code subset.',
  INPUT_LIMIT: 'Check for empty files and inputs that exceed the size limits.',
}

export function DownloadButton({ label, name, raw, primary = false }: {
  label: string; name: string; raw: string; primary?: boolean
}) {
  return <button type="button" className={primary ? 'btn primary' : 'btn'}
    onClick={() => download(name + '.json', raw)}>
    <Download size={15} aria-hidden />{label}
  </button>
}

export function Failure({ error }: { error: unknown }) {
  const message = error instanceof Error && !(error instanceof SyntaxError)
    ? error.message : 'Unable to process this request.'
  return <div role="alert" className="sr-warning">
    <TriangleAlert size={16} aria-hidden />{message} {remedies[message]}
  </div>
}

export function Details({ label, data }: { label: string; data: unknown }) {
  return <details className="sr-details">
    <summary>{label}</summary>
    <pre tabIndex={0}>{typeof data === 'string' ? data : JSON.stringify(data, null, 2)}</pre>
  </details>
}
