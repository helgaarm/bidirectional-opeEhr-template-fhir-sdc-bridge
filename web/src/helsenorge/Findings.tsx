import { CircleAlert, Download, FileJson, FileText, Link2, TriangleAlert } from "lucide-react"
import { download } from "../api"
import { display } from "../files"
import type { Review } from "./review"

export function Save({ name, raw, label, primary = false }: {
  name: string; raw: string; label: string; primary?: boolean
}) {
  return <button className={primary ? "btn primary" : "btn"} type="button"
    onClick={() => download("helsenorge-" + name, raw)}><Download aria-hidden />{label}</button>
}

export function Status({ review }: { review: Review }) {
  const blocked = review.data.status === "blocked"
  return <span className={"hn-status" + (blocked ? " hn-error" : "")} role="status">
    {blocked ? <CircleAlert size={15} aria-hidden /> : <TriangleAlert size={15} aria-hidden />}
    {blocked ? "Blocked" : "Review required"}
  </span>
}

function Document({ name, title, raw }: { name: string; title: string; raw: string }) {
  const json = name.endsWith(".json")
  const formatted = name.endsWith("-result.json") || name === "questionnaire.json"
  return <details className="hn-document">
    <summary>{json ? <FileJson size={16} aria-hidden /> : <FileText size={16} aria-hidden />}{title}</summary>
    <div><Save name={name} label={"Download " + (title.startsWith("Task") ? title : title[0].toLowerCase() + title.slice(1))} raw={raw} /></div>
    <pre tabIndex={0}>{formatted ? display(raw) : raw}</pre>
  </details>
}

export function Files({ review }: { review: Review }) {
  const { source, action, mapping, target, response, result, explanation } = review
  return <div className="hn-files">
    <Document name="source.json" title={action === "task" ? "Task or Bundle" :
      action === "project" ? "Source Web Template" : "Source Questionnaire"} raw={source} />
    {mapping && <Document name="translations.json" title="Translation manifest" raw={mapping} />}
    {target && <Document name="questionnaire.json" title="Draft Questionnaire" raw={target} />}
    {response && <Document name="response.json" title="Checked response" raw={response} />}
    <Document name={action + "-result.json"} title="Complete result" raw={result} />
    {explanation && !response && <Document name={action + "-report.txt"} title="Text report" raw={explanation} />}
  </div>
}

function Workflow({ task }: { task: NonNullable<Review["data"]["task"]> }) {
  return <section className="hn-workflow">
    <h3><Link2 size={17} aria-hidden />Task route · {task.route}</h3>
    {task.taskPointer && <p>Task at <code>{task.taskPointer}</code></p>}
    {!!task.variants?.length && <>
      <ul>{task.variants.map(variant => <li key={variant.pointer}>
        <strong>{variant.language || "Check source language"}</strong>
        <code>{variant.pointer}</code>
        {task.focusPointer === variant.pointer && <span className="pill">Task focus</span>}
      </li>)}</ul>
      <p>A Task reference alone cannot establish language preference or translation equivalence.</p>
    </>}
  </section>
}

// Explain common findings without interpreting data or changing the local decision.
const hints: Record<string, string> = {
  REQUIRED_BOOLEAN_ABSENCE_REVIEW: "Check for an explicit answer. Refero 26.0.14 could insert false before any interaction.",
  EMBEDDED_TRANSLATION_CONFLICT: "An embedded translation disagrees with the manifest or has an unsupported structure.",
  TRANSLATIONS_PRESERVED_IN_MANIFEST: "The original language extensions are in the result manifest. The draft has one language.",
  Q_CONDITIONS_REQUIRE_RESPONSE: "Review conditional behaviour separately with representative responses.",
  BILINGUAL_REVIEW_REQUIRED: "Have a bilingual reviewer check the wording and meaning of each variant.",
  OPTIONAL_BOOLEAN_ABSENCE_REVIEW: "Keep a blank answer distinct from No. In local tests Refero 26.0.14 could insert false before any interaction.",
  SDF_DRAFT_PROFILE_UNVERIFIED: "The published draft cannot establish compatibility with the deployed service.",
  HN_STRICT_TARGET_UNVERIFIED: "Strict mode withholds drafts while profile compatibility remains unverified.",
  HN_BASE_PROJECTION_BLOCKED: "The underlying Web Template conversion withheld its Questionnaire.",
  HN_INPUT_REFUSED: "Check the original JSON for syntax errors, duplicate keys and unsupported content.",
  TRANSLATION_SOURCE_MISMATCH: "The manifest expects a different Questionnaire. Even a newline changes the digest.",
  TRANSLATION_TEMPLATE_MISMATCH: "Use the exact Web Template identified by this manifest.",
  LANGUAGE_NOT_SUPPLIED: "Choose a language tag listed in the manifest.",
  QR_LANGUAGE_UNAVAILABLE: "The draft response omits the language used to answer the form.",
  QR_LANGUAGE: "Check the response language against the selected form.",
  QR_QUESTIONNAIRE: "Check the reference against the exact canonical URL and version.",
  QR_SUBJECT_UNAVAILABLE: "The response has no subject. The workbench never supplies one.",
  QR_CHECK_WITHHELD_FOR_FORM: "Resolve the form findings before checking the response.",
  TASK_ACCESS_REVIEW: "Confirm permissions and recipient details separately.",
  TASK_CATALOGUE_UNRESOLVED: "This local check cannot resolve a catalogue entry.",
  TASK_VARIANTS_UNVERIFIED: "Compare labels, answer codes and logic across languages.",
}

export function Findings({ review }: { review: Review }) {
  const { data: { issues, task, policy }, mode, date } = review
  return <div className="hn-findings">
    {task && <Workflow task={task} />}
    <div className="bar">
      <h3>Local findings ({issues.length})</h3>
      <p>{policy.id} · {policy.version} · {mode} · {date}</p>
    </div>
    <ul>{issues.map(({ code, document, pointer, severity }, i) =>
      <li key={i}>
        <span className={"hn-status" + (severity === "error" ? " hn-error" : "")}>
          {severity === "error" ? <CircleAlert size={14} aria-hidden /> : <TriangleAlert size={14} aria-hidden />}
          {severity}
        </span>
        <div><code>{code}</code>{hints[code] && <p>{hints[code]}</p>}</div>
        <span>{document} <code>{pointer || "(root)"}</code></span>
      </li>)}
    </ul>
    {!issues.length && <p>No issues reported by these checks. Independent review is still required.</p>}
    {review.explanation && <Document name={review.action + "-report.txt"} title="Readable report" raw={review.explanation} />}
  </div>
}
