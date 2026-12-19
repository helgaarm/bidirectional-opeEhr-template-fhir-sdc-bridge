# Independent clinical authoring · 0.2.0

Use [ClinicalModel 0.3.0](clinical-model.md) to express event scopes, explicit absent values and measurement constraints and check synthetic occurrences. Paired drafts remain limited to 0.2.0.

Start with a clinical definition. A form designer can arrange its prompts independently, or request a first draft in clinical order. This experiment generates a FHIR R4 Questionnaire and a draft openEHR OPT from one definition. **Use synthetic inputs for local review only.** The outputs do not establish a diagnosis, capture an event or authorize a clinical write.

See the [schema](../../schemas/authoring-model.schema.json), [decision](../adr/0018-independent-authoring.md), [evidence and counterexamples](../research/authoring-validation.md) and [previous canonical contract](canonical-model-v1.md).

## Try the clinical-only example

Use Linux, Python 3.12 and JDK 21. The first build can fetch the [locked Java dependencies](../../core/dependencies.sha256). With a prepared cache, omit `--fetch` and keep the host offline. Run from the checkout root.

```sh
set -eu
umask 077
python3 -IB scripts/core.py --fetch build
work=$(mktemp -d)
src=examples/authoring/clinical-only.json
out="$work/review.json"
python3 -IB scripts/core.py validate authoring "$src"
python3 -IB scripts/core.py author "$src" extended 2026-12-18 clinical-order > "$out"
python3 -IB scripts/core.py verify-authoring "$src" "$out"
python3 -IB scripts/core.py explain-authoring "$src" "$out" > "$work/review.md"
python3 -IB scripts/core.py export-authoring "$src" "$out" questionnaire > "$work/questionnaire.json"
python3 -IB scripts/core.py export-authoring "$src" "$out" opt > "$work/template.opt"
```

The [Nynorsk input](../../examples/authoring/clinical-only.json) has three clinical nodes. Its presentation, bindings and rules are empty. `clinical-order` copies the authored clinical labels, group hierarchy and identifiers into an explicit, unapproved `proposedView`. There is no label matching. Inspect the wording, role and order before using the proposal. The input remains unchanged. Adopting a view requires a new reviewed source revision.

For the [English history](../../examples/authoring/symptom-history.json) or [Bokmål episodes](../../examples/authoring/episode-review.json) use `author FILE extended YYYY-MM-DD`. The default layout, `authored`, requires a complete supplied view. Requesting `clinical-order` for a populated view fails. In [paired measurements](../../examples/authoring/paired-measurements.json), even extended mode withholds both outputs. A model may pass source validation and exceed both writers' capabilities.

## Contract

```mermaid
classDiagram
    AuthoringModel "1" *-- "1..64" AuthorNode : clinical
    AuthoringModel "1" *-- "0..96" AuthorItem : presentation
    AuthoringModel "1" *-- "0..64" AuthorBinding : bindings
    AuthoringModel "1" *-- "0..32" AuthorCondition : rules
    AuthorNode "0..1" <-- "0..*" AuthorNode : parent
    AuthorItem "0..1" <-- "0..*" AuthorItem : parent
    AuthorBinding --> AuthorNode : clinicalId
    AuthorBinding --> AuthorItem : presentationId
    AuthorNode *-- AuthorOccurrences
    AuthorNode *-- AuthorUnit
    AuthorNode *-- AuthorTerm
    AuthorCondition --> AuthorItem : source and target
```

The definition has a stable model ID, separate three-part business version, schema version, draft status, title and language. This paired experiment supports one language per input, `en`, `nb` or `nn`. Node and view IDs occupy separate namespaces, are unique within each and use up to 48 lowercase ASCII letters, digits and hyphens with a leading letter. Reference earlier groups by ID. Sibling order follows the array. Up to 16 levels are allowed. Text is plain Unicode. Control and format characters, blank labels, dangling parents and empty groups are refused.

| Area | Author declares | Operational meaning |
|---|---|---|
| Clinical | Groups and fields, label, definition, subject, timing, bounds and type | The same wording may refer to a relative and a patient. Preserve these declarations even if a target lacks the distinction. |
| Domain | Boolean, text, count or quantity | Quantity has explicit units, optional decimal limits with inclusive flags and optional fractional precision per unit. An omitted precision differs from zero. Reject an interval with no representable value at the supplied precision. |
| Terminology | System, code, version and proposed or unresolved state | Opaque author assertions. No resolution, equivalence, licence grant or exported target code. |
| Context | Explicit needs including subject, respondent, event time, occurrence identity, missingness, provenance, encounter, protocol or state | Requirements only. There is no patient, clock, inferred value or supplied context in a definition. |
| Presentation | Group, question or display, each with a local ID, parent and label | Presentation-only groups are allowed. They inherit requiredness if any immediate child is required. Display items provide text only. |
| Binding | Explicit clinical and presentation IDs | One-to-one in this projection. Bind each question and field, and every clinical group except a 1..1 wrapper whose binding may be omitted. Bindings must retain the full ordered chain of bound ancestors. Group-to-question, display, duplicate and cross-repeat links fail. |
| Behaviour | One typed `enable-when-boolean` rule per affected question | The source is an earlier mandatory, single Boolean sibling. The dependent question is optional. Literal false remains false. No code, FHIRPath or uploaded expression executes. |

Use `occurs.min` and `occurs.max` for counts within a parent. A null maximum means unbounded. A present clinical field always requires one value in the draft OPT. The contract cannot yet express an absent value on a mandatory ELEMENT or separate null flavours. Leave such source models in the import pipeline. In particular, the [missing CKM context](../research/norwegian-question-context.md) cannot be resolved by choosing an allowed code.

## How the two projections differ

| Input or policy | FHIR 4.0.1 | OPT XML v1 |
|---|---|---|
| Clinical groups | Only bound groups carry clinical counts into the view | CLUSTER within an unmanaged COMPOSITION → EVALUATION → ITEM_TREE |
| Prompt, grouping and display | Item text, type, hierarchy and order. The view ID supplies the linkId | Clinical grouping and labels only. The writer repeats each label as a term description |
| Boolean, text and count | boolean, text and integer | ELEMENT/value typed DV_BOOLEAN, DV_TEXT or DV_COUNT. Numeric range and text formatting need independent review |
| Multiplicity | Required and repeats relative to the parent | Child occurrences are distinct from shared attribute existence and collection cardinality. Present CLUSTERs require at least one child |
| Optional condition | Single equality test in enableWhen | Visibility has no storage constraint |
| Definitions, clinical role, subject, timing, terms and other context | Source and report only | Source and report only. The source digest binds the assumed structure without encoding these meanings |
| Quantity domains, minimum above one or finite maximum above one | Both outputs withheld | Both outputs withheld |
| Potentially empty clinical group | Both outputs withheld | Mandatory collection could introduce an unintended requirement |

The generic EVALUATION is an unreviewed storage choice for this experiment. Strict mode refuses it. An extended run permits a pair for inspection and reports assumptions and losses. A refusal never releases a partial pair. No QuestionnaireResponse, Composition, clinical mapping, SDC profile claim or Helsenorge integration is created. The original subject, timing and precise meaning require the authored source.

## API, comparison and reproducibility

The Java entry points are [Authoring](../../core/src/main/java/org/openehr/bridge/Authoring.java) and [AuthoringDiff](../../core/src/main/java/org/openehr/bridge/AuthoringDiff.java). They take bounded UTF-8 input bytes and use the schemas under `bridge.schemas`. Use [Bridge.validate](../../core/src/main/java/org/openehr/bridge/Bridge.java) with kind `authoring` for schema and graph checks. See [Java, TypeScript and .NET transport checks](../../scripts/check-contracts.sh). The contract records carry values. Java performs the validation and projection.

| Command after `python3 -IB scripts/core.py` | Result |
|---|---|
| `validate authoring FILE` | Diagnostics for shape, references, constraints, bindings and conditions. Exit 2 on invalid input |
| `author FILE strict\|extended YYYY-MM-DD [authored\|clinical-order]` | Review envelope on success. Exit 3 with a blocked report when a definition or policy fails. Malformed input, invalid options or unavailable files return exit 2 |
| `verify-authoring FILE RESULT` | Reproduce the entire output from source bytes, policy, mode, layout and date. Identical blocked reports can verify |
| `explain-authoring FILE RESULT` | Markdown with affected target, path, reason and severity after replay |
| `export-authoring FILE RESULT questionnaire\|opt` | Exact generated bytes after successful replay of a review result |
| `author-diff BEFORE AFTER` | Align two valid definitions of one model family by explicit IDs. Reject different model IDs. Compare structure, timing, subject, terminology, value constraints, prompts, bindings and conditions |

`author-diff` does not need either target. It uses the declared target ID for rules, clinical ID for bindings and sibling order for each tree. A change of ID appears as removal and addition. Object property order and the order of independent bindings and rules do not affect alignment. Arrays within a field, including terms, remain order-sensitive. `declaredPropertiesEqual` concerns this comparison only. `semanticEquivalence` stays unassessed.

The result carries source and clinical hashes, the run date, mode, layout, versioned policy, identifiers, per-target hashes, paths, losses and separate structural and verified clinical binding counts. The clinical hash uses compact UTF-8 JSON of schemaVersion, id, version, status, language, title, clinical and context with sorted object keys, clinical nodes in depth-first preorder and other array order retained. It drives draft OPT identity. A prompt edit at fixed metadata changes the source hash while leaving the clinical hash intact. A new business version changes the clinical hash. Preserve the complete original file and result, including the manifest. A digest verifies identity under replay and cannot authenticate a reviewer.

## Compatibility and safety

The independently authored contract is additive. A 0.1.0 import retains its native evidence and cannot be relabelled 0.2.0. The only lowering to 0.1.0 is an internal, validated clinical package for the existing draft OPT writer. No automatic source migration or reciprocal upgrade exists. A future migration must bind both versions, map every identifier, report constraints with no destination and invalidate affected reviews.

Run locally with trusted scripts and dependencies. The core limits input to 1 MiB, rejects duplicate keys, non-integer JSON numbers and trailing data, and blocks schema retrieval. The draft OPT writer has a 65,536-byte cap. The independent reader rejects DTDs, new attributes, foreign elements, altered provenance and changed placement. The standalone standards checks cannot establish that two files belong to the same source. Run the [combined replay](../research/authoring-validation.md) before relying on the engineering evidence.
