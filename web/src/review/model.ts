// View models for the local semantic bridge. Eligibility, terminology, ranking,
// and verification all come from Java, never from the browser.
export type Definitions = {
  source: string
  templates: string[]
  catalog: string
  conceptMap?: string
}

export type Coding = { code: string; version: string; system: string }
type Item = { linkId: string; required: boolean; repeats: boolean }
type Node = { nodeId: string; rmClass: string; occurrences: { min: number; max: number | null } }
export type Question = {
  questionId: string
  label: string
  pointer: string
  eligibleCount: number
  status: 'proposed' | 'ambiguous' | 'unresolved'
  blockers: string[]
  source: Item & { type: string; code?: Coding; groups: Item[] }
}

export type Candidate = {
  candidateId: string
  questionId: string
  templateSha256: string
  targetPointer: string
  label: string
  eligible: boolean
  shapeCompatible: boolean
  indexChecksPassed: boolean
  lexicalScore: number
  blockers: string[]
  target: Node & { path: string; groups: Node[] }
  binding?: { concept?: Coding; evidence: string }
  terminology: { reason: string; provenance?: { url: string; version: string; pointer?: string } }
}

type Lock = { sha256: string; modelSha256: string }

export type Discovery = {
  schemaVersion: string
  engineVersion: string
  discoveryId: string
  status: Question['status']
  catalog: { id: string; version: string; author: string; effectiveFrom: string; sha256: string }
  source: Lock & { url?: string; version?: string; fhirVersion: string }
  templates: (Lock & { templateId: string; webTemplateVersion: string })[]
  conceptMapSha256: string | null
  candidates: Candidate[]
  questions: Question[]
  coverage: {
    questions: number
    withCompatibleStructure: number
    passingIndexChecks: number
    withCodeAndStructureEvidence: number
    templatesCoveringAllQuestions: string[]
  }
  losses: { document: string; code: string; pointer: string; templateSha256?: string }[]
}

export type Advice = {
  discoveryId: string
  suggestions: { candidateId: string; explanation: string; uncertainty: string }[]
  abstentions: string[]
}

export type Decision = {
  candidateId: string
  status: 'pending' | 'approved' | 'rejected'
  rationale: string
  evidence: string
}

export type Metadata = { id: string; version: string; reviewer: string; reviewedAt: string }
export type Draft = Metadata & {
  schemaVersion: string
  scope: 'review-only'
  discoveryId: string
  decisions: Decision[]
}

export function startDraft(discovery: Pick<Discovery, 'schemaVersion' | 'discoveryId' | 'candidates'>): Draft {
  return {
    schemaVersion: discovery.schemaVersion, id: '', version: '', scope: 'review-only',
    discoveryId: discovery.discoveryId, reviewer: '', reviewedAt: '',
    decisions: discovery.candidates.filter(c => c.eligible).map(({ candidateId }) =>
      ({ candidateId, status: 'pending', rationale: '', evidence: '' })),
  }
}

export function changeDecision(draft: Draft, id: string, edit: Partial<Omit<Decision, 'candidateId'>>): Draft {
  return {
    ...draft,
    decisions: draft.decisions.map(d => d.candidateId === id ? { ...d, ...edit } : d),
  }
}

export function isRecorded(d: Decision): boolean {
  return d.status !== 'pending' && [d.evidence, d.rationale].every(
    value => value.length <= 512 && value.trim().length > 0 && value === value.trim()
      && !/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(value),
  )
}

export function metadataIssue(m: Metadata, effectiveFrom: string): string | undefined {
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(m.id)
      || !/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(m.reviewer)) {
    return 'Enter a rule set ID and reviewer ID. Start with a letter or number and use only letters, numbers, dots, underscores or hyphens.'
  }
  if (!/^\d{1,9}\.\d{1,9}\.\d{1,9}$/.test(m.version)) return 'Enter a three-part version such as 1.0.0.'
  if (!/^\d{4}-\d{2}-\d{2}$/.test(m.reviewedAt) || m.reviewedAt < effectiveFrom) {
    return 'Choose a review date on or after ' + effectiveFrom + '.'
  }
}

export type Receipt = {
  status: 'verified' | 'blocked'
  discoveryId: string
  reviewSha256: string
  scope: string
  clinicalApproval: boolean
  clinicalEquivalence: string
  blockers: string[]
  mappingSha256?: string
  record: Draft
}

export function validPin(pin: string) {
  return /^[a-f0-9]{64}$/.test(pin)
}

// Only offer the exact mapping bytes returned by Java for this specific replay.
// Do not stringify the receipt's parsed mapping or derive any trust pin here.
export async function reviewOutput(
  reply: { result: string; target: string }, discoveryId: string, pin: string,
) {
  const receipt: Receipt = JSON.parse(reply.result)
  if (receipt.discoveryId !== discoveryId || receipt.reviewSha256 !== pin || !validPin(pin)
      || receipt.record.discoveryId !== discoveryId || receipt.record.scope !== 'review-only'
      || receipt.scope !== 'review-only' || receipt.clinicalApproval !== false
      || receipt.clinicalEquivalence !== 'not-assessed') {
    throw new Error('The receipt does not match this engineering review.')
  }
  const verified = receipt.status === 'verified' && receipt.blockers.length === 0
    && validPin(receipt.mappingSha256 ?? '') && !!reply.target
  if (!verified && receipt.status !== 'blocked') throw new Error('Incomplete verification result.')
  if (verified) {
    const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(reply.target))
    const sha256 = Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('')
    if (sha256 !== receipt.mappingSha256) throw new Error('The mapping bytes differ from the verified receipt.')
  }
  return { receipt, raw: reply.result, mapping: verified ? reply.target : undefined }
}
