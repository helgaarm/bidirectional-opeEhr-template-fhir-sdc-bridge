import { CircleAlert, Download, FileJson, FileText, Link2, TriangleAlert } from "lucide-react"
import { download } from "../api"
import { display } from "../files"
import type { Finding, Review, Variant } from "./review"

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
  const { source, action, mapping, target, response, result, explanation, reExport } = review
  return <div className="hn-files">
    <Document name="source.json" title={action === "task" ? "Task or Bundle" :
      action === "project" ? "Source Web Template" : action === "authoring" ? "Original file" : "Source Questionnaire"} raw={source} />
    {reExport && <Document name="re-export.json" title="Re-exported file" raw={reExport} />}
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
  REQUIRED_BOOLEAN_ABSENCE_REVIEW: "Even a required checkbox could start as false in local Refero tests. Confirm an explicit answer.",
  EMBEDDED_TRANSLATION_CONFLICT: "An embedded translation disagrees with the manifest or has an unsupported structure.",
  TRANSLATIONS_PRESERVED_IN_MANIFEST: "The original language extensions are in the result manifest. The draft has one language.",
  Q_CONDITIONS_REQUIRE_RESPONSE: "Review conditional behaviour separately with representative responses.",
  BILINGUAL_REVIEW_REQUIRED: "Have a bilingual reviewer check the wording and meaning of each variant.",
  OPTIONAL_BOOLEAN_ABSENCE_REVIEW: "Keep a blank answer distinct from No. In local tests Refero could insert false before any interaction.",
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
  QR_BOOLEAN_INTENT_UNVERIFIED: "A Boolean alone cannot show who chose it. Refero could set false automatically in local tests. Check for evidence of a deliberate answer.",
  QR_BOOLEAN_UNANSWERED: "Keep an unanswered Boolean distinct from No. Do not supply a default.",
  QR_COMPLETED_AGAINST_DRAFT: "The response is marked complete while the form is still a draft. Confirm which version was administered.",
  ACCESS_POLICY_UNRESOLVED: "Confirm the access policy with the service owner. An editor default cannot grant permission.",
  AUTHORING_SEARCHSET_REQUIRED: "Use a Structor searchset with embedded forms. Inspect an attached Task collection in Task / Bundle.",
  AUTHORING_CONTAINER_CHANGED: "The file changed between a single Questionnaire and a Bundle. Check all expected variants.",
  AUTHORING_VARIANT_MISSING: "The export lacks an expected language variant. Check the original language tag and restore the missing form.",
  AUTHORING_VARIANT_ADDED: "Verify the identity and source of the added language variant.",
  AUTHORING_VARIANT_STRUCTURE: "Compare item order, constraints, choices and defaults across the language variants.",
  AUTHORING_MIXED_VERSIONS: "Verify that the variants belong to the same form version before editing them together.",
  AUTHORING_VERSION_CHANGED: "Keep the administered version with each response. A later export cannot establish that version.",
  AUTHORING_SECURITY_CHANGED: "Compare the access labels with the original. Do not infer access from the export.",
  AUTHORING_EXPERIMENTAL_CHANGED: "The experimental flag changed or disappeared. Confirm the intended use of this form.",
  AUTHORING_NAME_CHANGED: "Check the technical name against the original for this language.",
  AUTHORING_CODE_COLLISION: "The same code occurs in different systems or versions. Structor may show one translated label for different choices.",
  AUTHORING_DISPLAY_CHANGED: "Compare the option label with the system, version and code in the original language variant.",
  AUTHORING_INITIAL_SELECTED_CHANGED: "The initial option selection changed. Check defaults separately from recorded answers.",
  AUTHORING_ACCESS_REVIEW: "Confirm access rules independently before using the form.",
  AUTHORING_MODULE_PROVENANCE_REVIEW: "If items came from a subform, retain its identity, version, digest and item references before assembly.",
  AUTHORING_BILINGUAL_REVIEW: "Have a bilingual reviewer compare prompts, help and answer choices in each language.",
  AUTHORING_NYNORSK_MISSING: "Check the Nynorsk requirement for Helsenorge publication.",
  AUTHORING_TEXT_LIMIT_REVIEW: "Ask the form designer to confirm an appropriate text length limit.",
  AUTHORING_REPEAT_LIMIT_REVIEW: "Ask the form designer to confirm an appropriate repeat limit.",
  TASK_ACCESS_REVIEW: "Confirm permissions and recipient details separately.",
  TASK_CATALOGUE_UNRESOLVED: "This local check cannot resolve a catalogue entry.",
  TASK_VARIANTS_UNVERIFIED: "Compare labels, answer codes and logic across languages.",
}

function FileIdentity({ title, digest, variants }: { title: string; digest: string; variants?: Variant[] }) {
  return <div>
    <dt>{title}
      {variants?.map(({ pointer, language }) => <span key={pointer} className="pill">{language || "Check language"}</span>)}
    </dt>
    <dd><code>{digest}</code></dd>
  </div>
}

// One explanation per code across variants. Keep each file and location, and leave the report order intact.
function groupFindings(issues: Finding[]) {
  const groups = new Map<string, Finding[]>()
  for (const issue of issues) {
    const key = issue.severity + "/" + issue.code
    const group = groups.get(key)
    if (group) group.push(issue)
    else groups.set(key, [issue])
  }
  return [...groups.values()].sort(([a], [b]) => Number(b.severity === "error") - Number(a.severity === "error"))
}

export function Findings({ review }: { review: Review }) {
  const { data: { issues, task, policy, sourceSha256, reExportSha256, authoring }, mode, date } = review
  const groups = review.action === "authoring" ? groupFindings(issues) : issues.map(issue => [issue])
  return <div className="hn-findings">
    {task && <Workflow task={task} />}
    {review.action === "authoring" && reExportSha256 && <dl className="hn-digests">
      <FileIdentity title="Original file · SHA-256" digest={sourceSha256} variants={authoring?.sourceVariants} />
      <FileIdentity title="Re-exported file · SHA-256" digest={reExportSha256} variants={authoring?.reExportVariants} />
    </dl>}
    <div className="bar">
      <h3>Local findings ({issues.length})</h3>
      <p>{policy.id} · {policy.version} · {mode} · {date}</p>
    </div>
    <ul>{groups.map((group, i) => {
      const { code, severity } = group[0]
      return <li key={i}>
        <span className={"hn-status" + (severity === "error" ? " hn-error" : "")}>
          {severity === "error" ? <CircleAlert size={14} aria-hidden /> : <TriangleAlert size={14} aria-hidden />}
          {severity}
        </span>
        <div><code>{code}</code>{hints[code] && <p>{hints[code]}</p>}</div>
        <div>{group.map(({ document, pointer }, index) =>
          <div key={index}>{document} <code>{pointer || "(root)"}</code></div>)}</div>
      </li>
    })}
    </ul>
    {!issues.length && <p>No issues reported by these checks. Independent review is still required.</p>}
    {review.explanation && <Document name={review.action + "-report.txt"} title="Readable report" raw={review.explanation} />}
  </div>
}
