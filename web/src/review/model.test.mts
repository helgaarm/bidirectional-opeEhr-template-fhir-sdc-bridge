import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import {
  changeDecision, isRecorded, metadataIssue, reviewOutput, startDraft, validPin,
  type Candidate, type Draft, type Receipt,
} from './model.ts'

const fixture: Draft = JSON.parse(readFileSync(
  new URL('../../../examples/semantic/fixture-review.json', import.meta.url), 'utf8',
))
const pin = '55708127de014bb4399a4e30cb0f75eb4f697757e06788fff95e249cadd2c12e'
const ids = fixture.decisions.map(d => d.candidateId)
const discovery = {
  schemaVersion: fixture.schemaVersion,
  discoveryId: fixture.discoveryId,
  candidates: [
    { eligible: true, candidateId: ids[0] },
    { eligible: false, candidateId: 'blocked' },
    { eligible: true, candidateId: ids[1] },
  ] as Candidate[],
}

test('fresh drafts contain all and only eligible pairs, with no implied decision or reviewer', () => {
  const draft = startDraft(discovery)
  assert.equal(draft.scope, 'review-only')
  assert.equal(draft.discoveryId, fixture.discoveryId)
  assert.equal(draft.reviewer, '')
  assert.equal(draft.reviewedAt, '')
  assert.deepEqual(draft.decisions.map(d => d.candidateId), ids)
  assert.ok(draft.decisions.every(d => d.status === 'pending' && !d.rationale && !d.evidence))
  assert.deepEqual(startDraft({ ...discovery, candidates: [] }).decisions, [])
})

test('deciding one pair never accepts or rejects an alternative and cannot add a blocked pair', () => {
  const before = startDraft(discovery)
  const first = changeDecision(before, ids[0], { status: 'approved' })
  assert.equal(first.decisions[0].status, 'approved')
  assert.equal(first.decisions[1].status, 'pending')
  assert.equal(before.decisions[0].status, 'pending')
  assert.deepEqual(changeDecision(first, 'blocked', { status: 'approved' }), first)
  const second = changeDecision(first, ids[1], { status: 'rejected' })
  assert.deepEqual(second.decisions.map(d => d.status), ['approved', 'rejected'])
  assert.equal(isRecorded(second.decisions[1]), false)
})

test('both choices require a rationale, reference, and plain text', () => {
  const d = fixture.decisions[0]
  assert.ok(isRecorded(d))
  assert.ok(isRecorded({ ...d, status: 'rejected' }))
  assert.ok(!isRecorded({ ...d, status: 'pending' }))
  for (const invalid of ['', ' ', ' trailing ', 'a\nb', 'a\u202eb', 'a'.repeat(513)]) {
    assert.ok(!isRecorded({ ...d, evidence: invalid }))
    assert.ok(!isRecorded({ ...d, rationale: invalid }))
  }
})

test('draft metadata hints cover required identifiers, version and effective date', () => {
  const date = fixture.reviewedAt
  assert.equal(metadataIssue(fixture, date), undefined)
  for (const change of [{ id: '' }, { reviewer: 'a b' }, { version: 'v1' }, { reviewedAt: '2026-01-01' }]) {
    assert.ok(metadataIssue({ ...fixture, ...change }, date))
  }
})

const receipt: Receipt = {
  status: 'verified', record: fixture, discoveryId: fixture.discoveryId, reviewSha256: pin,
  scope: 'review-only', clinicalApproval: false, clinicalEquivalence: 'not-assessed',
  blockers: [], mappingSha256: '45b6d8acd2a72c4b22185da5371e0b52e9c77da329b716655acf12939ee4b0b7',
}

test('only the exact Java target is offered for verified export, never a parsed receipt', async () => {
  const target = readFileSync(new URL('../../../mappings/openehr/semantic-equipment-test.json', import.meta.url), 'utf8')
  const result = JSON.stringify(receipt)
  const verified = await reviewOutput({ result, target }, fixture.discoveryId, pin)
  assert.equal(verified.mapping, target)
  const blocked = { ...receipt, status: 'blocked', blockers: ['UNRESOLVED_FORM'] }
  const refusal = await reviewOutput({ result: JSON.stringify(blocked), target }, fixture.discoveryId, pin)
  assert.equal(refusal.mapping, undefined)
  assert.deepEqual(refusal.receipt.blockers, ['UNRESOLVED_FORM'])
  await assert.rejects(reviewOutput({ result, target: '' }, fixture.discoveryId, pin))
  await assert.rejects(reviewOutput({ result, target: target + ' ' }, fixture.discoveryId, pin))
})

test('stale discovery, other digest, widened scope or incomplete verification cannot offer an export', async () => {
  assert.ok(validPin(pin))
  for (const bad of ['', pin.toUpperCase(), pin + ' ', pin.slice(1)]) assert.ok(!validPin(bad))
  for (const change of [
    { reviewSha256: '1'.repeat(64) }, { discoveryId: '2'.repeat(64) }, { scope: 'write' },
    { clinicalApproval: true }, { clinicalEquivalence: 'approved' }, { mappingSha256: '' },
    { blockers: ['UNRESOLVED_FORM'] }, { status: 'proposed' },
  ]) {
    const result = JSON.stringify({ ...receipt, ...change })
    await assert.rejects(reviewOutput({ result, target: '{}' }, fixture.discoveryId, pin))
  }
})
