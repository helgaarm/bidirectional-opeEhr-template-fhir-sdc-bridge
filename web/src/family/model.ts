const policy = "family-interview/1.0.0"
export const events = {
  a: { name: "Relative A", date: "2024-05-01", field: "statement" },
  b: { name: "Relative B", date: "2023-06-01", field: "answer-b" },
  c: { name: "Relative C", date: "2025-06-12", field: "answer-c" },
} as const
export const personalChoices = ["yes", "no"] as const
export const relativeChoices = [...personalChoices, "withheld", "absent"] as const
export const labels = { yes: "Yes", no: "No", withheld: "Answer withheld", absent: "Details absent" }

export type Relative = keyof typeof events
export type Choice = typeof relativeChoices[number]
type Personal = typeof personalChoices[number]
type Entry = { id: Relative; choice?: Choice }
export type Draft = { personal?: Personal; relatives: Entry[] }
export type Request = { policy: typeof policy; personal: Personal; relatives: Required<Entry>[] }

export function blank(): Draft {
  return { relatives: [{ id: "a" }, { id: "b" }] }
}

export function example(): Draft {
  return { personal: "no", relatives: [{ id: "a", choice: "withheld" }, { id: "b", choice: "absent" }] }
}

export function nextRelative(draft: Draft) {
  return (Object.keys(events) as Relative[]).find(id => !draft.relatives.some(entry => entry.id === id))
}

export function move(draft: Draft, index: number, direction: -1 | 1): Draft {
  const relatives = draft.relatives.slice()
  const to = index + direction
  if (!relatives[index] || !relatives[to]) return draft
  const [entry] = relatives.splice(index, 1)
  relatives.splice(to, 0, entry)
  return { ...draft, relatives }
}

// Only explicit answers can leave the editor. Preserve identity and presentation order.
export function submission(draft: Draft): Request | undefined {
  const { personal, relatives } = draft
  if (!personal || !personalChoices.includes(personal) || !relatives.length || relatives.length > 3) return
  const answers: Request["relatives"] = []
  for (const { id, choice } of relatives) {
    if (!Object.hasOwn(events, id) || answers.some(entry => entry.id === id)
        || !choice || !relativeChoices.includes(choice)) return
    answers.push({ id, choice })
  }
  return { policy, personal, relatives: answers }
}
