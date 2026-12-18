import { useRef, useState } from 'react'
import { FileCheck2, FlaskConical, ShieldCheck } from 'lucide-react'
import { example, readFile, run } from '../api'
import { reviewOutput, validPin, type Definitions } from './model'
import { Details, DownloadButton, Failure } from './Shared'

// Published separately from the fixture in docs/tutorials/milestone7-semantic.md.
// Never compute this value from a file or use it for uploaded decisions.
const TEST_PIN = '55708127de014bb4399a4e30cb0f75eb4f697757e06788fff95e249cadd2c12e'

type Input = { name: string; raw: string; test: boolean }
type Output = Awaited<ReturnType<typeof reviewOutput>>
const blockers: Record<string, string> = {
  UNRESOLVED_FORM: 'At least one question lacks an approved reference.',
  MIXED_TEMPLATES: 'Selected references span multiple templates.',
  COMPETING_APPROVALS: 'A question has multiple approved references.',
  REUSE_SCOPE_CONFLICT: 'The combined rules failed the scope checks. Inspect the reuse report.',
}

export function Verification({ definitions, discoveryId, equipment }: {
  definitions: Definitions; discoveryId: string; equipment: boolean
}) {
  const [input, setInput] = useState<Input>()
  const [pin, setPin] = useState('')
  const [error, setError] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const [output, setOutput] = useState<Output>()
  const upload = useRef<HTMLInputElement>(null)

  async function load(file?: File) {
    setBusy(true)
    setError(undefined)
    setOutput(undefined)
    setInput(undefined)
    setPin('')
    try {
      if (file) {
        const raw = await readFile(file, 1024 * 1024)
        setInput({ raw, name: file.name, test: false })
      } else {
        if (upload.current) upload.current.value = ''
        const raw = await example('fixture-review')
        setInput({ raw, name: 'fixture-review.json', test: true })
        setPin(TEST_PIN)
      }
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  async function verify() {
    if (busy || !input || !validPin(pin)) return
    setError(undefined)
    setOutput(undefined)
    setBusy(true)
    try {
      const response = await run({ op: 'review', ...definitions, decisions: input.raw, pin })
      setOutput(await reviewOutput(response, discoveryId, pin))
    } catch (e) {
      setError(e)
    } finally {
      setBusy(false)
    }
  }

  return <div className="sr-halves">
    <section className="sr-stack sr-pad">
      <h3><FileCheck2 aria-hidden size={18} />Independent review</h3>
      <p>Upload a completed decision file and enter its SHA-256 from a separate, trusted review process.
        Java repeats discovery and checks that file against the whole template. The draft editor stays separate.</p>
      <label>Decision file
        <input ref={upload} type="file" accept=".json,application/json" disabled={busy} onChange={e => {
          const file = e.target.files?.[0]
          if (file) void load(file)
        }} />
      </label>
      {equipment && <div className="sr-row">
        <button type="button" className="btn" disabled={busy} onClick={() => void load()}>
          <FlaskConical size={16} aria-hidden />Load test review
        </button>
        <small>Synthetic file and public test digest</small>
      </div>}
      {input?.test && <p className="sr-warning">
        Simulation only. The reviewer is fictional. This public digest has no authority outside the equipment test.
      </p>}
      {input && <Details label={'Review file · ' + input.name} data={input.raw} />}
      <label>Trusted SHA-256
        <input className="sr-mono" type="text" value={pin} disabled={busy || !input} spellCheck={false}
          autoComplete="off" placeholder="64 lowercase hexadecimal characters" onChange={e => {
            setPin(e.target.value)
            setError(undefined)
            setOutput(undefined)
          }} />
      </label>
      {pin && !validPin(pin) && <small>Enter exactly 64 characters using 0–9 and a–f.</small>}
      <div><button type="button" className="btn primary" disabled={busy || !input || !validPin(pin)}
        onClick={() => void verify()}><ShieldCheck size={16} aria-hidden />{busy ? 'Checking…' : 'Verify review'}</button></div>
    </section>
    <section className="sr-stack sr-pad" aria-live="polite">
      <h3>Verification result</h3>
      {!!error && <Failure error={error} />}
      {!output && <p>Mapping export is locked until Java verifies the supplied file. Verification covers the
        engineering rules only. It cannot authenticate the reviewer or establish clinical equivalence.</p>}
      {output && <>
        <div className="sr-row">
          <strong className={'sr-badge ' + (output.mapping ? 'sr-ok' : 'sr-warn')}>
            {output.mapping ? 'Verified' : 'Blocked'}
          </strong>
          <span>{input?.test ? 'Synthetic test · ' : ''}Review only</span>
        </div>
        {output.receipt.blockers.map(code =>
          <div key={code} className="sr-warning"><code>{code}</code> {blockers[code]}</div>)}
        <p>{output.receipt.record.id} · {output.receipt.record.version} · {output.receipt.record.reviewer}
          {' · '}{output.receipt.record.reviewedAt}</p>
        {output.mapping ? <>
          <p>Clinical equivalence remains unassessed. These references cannot authorize clinical use or writes.</p>
          <div>Mapping SHA-256<code className="sr-block">{output.receipt.mappingSha256}</code></div>
        </> : <p>Java withheld the entire mapping. Check the receipt and review the proposed connections.</p>}
        <div className="sr-row">
          {output.mapping && <DownloadButton label="Export mapping" name="review-only-mapping" raw={output.mapping} primary />}
          <DownloadButton label="Download receipt" name="semantic-receipt" raw={output.raw} />
        </div>
        <Details label="Receipt and reuse checks" data={output.raw} />
        {output.mapping && <Details label="Mapping JSON" data={output.mapping} />}
      </>}
    </section>
  </div>
}
