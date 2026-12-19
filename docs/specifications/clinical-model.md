# ClinicalModel and ClinicalSample · 0.3.0

**Start with a clinical definition and check a synthetic example directly.** The patient and relative in the [family history](../../examples/clinical-models/family-history.json) both have a field labelled “Prior symptom”. The [sample](../../examples/clinical-samples/family-history.json) records false for the patient, a withheld answer about one relative and no details collection for another. The three meanings survive without generating a form.

See [ADR 0019](../adr/0019-scoped-clinical-model.md), [standards evidence](../research/clinical-constraints.md), [model schema](../../schemas/clinical-model.schema.json), [sample schema](../../schemas/clinical-sample.schema.json) and [test results](../../validation/authoring/constraints.json). Use synthetic inputs only. The neutral checker cannot authorize a clinical mapping. A separate [record policy](../mappings/family-composition.md) requires additional inputs.

## Try it locally

Follow the [onboarding guide](../tutorials/developer-onboarding.md) for JDK 21, Python 3.12 and the locked dependencies. The build may fetch dependencies only with `--fetch`. With the core cache already prepared run from the checkout root.

```sh
set -eu
umask 077
python3 -IB scripts/core.py build
name=family-history
m=examples/clinical-models/$name.json
s=examples/clinical-samples/$name.json
python3 -IB scripts/core.py validate authoring "$m"
python3 -IB scripts/core.py inspect-clinical "$m"
python3 -IB scripts/core.py check-clinical "$m" "$s"
python3 -IB scripts/core.py author-diff examples/authoring/paired-measurements.json examples/clinical-models/paired-measurements.json
```

`inspect-clinical` returns the identities, source and clinical hashes and the minimum number of rows permitted by structural counts. The minimum includes mandatory group rows, present mandatory collections and the least expensive combination of additional children needed for their total. It excludes presentation, temporal feasibility and byte size. It can exceed the 1,024-row sample limit. The exact integer is a decimal string. An optional episode group allows an empty sample.

`check-clinical` requires a model ID, business version and clinical digest from the **intended revision**. Confirm and review any definition change before creating a replacement sample. An edit to a prompt alone leaves this digest unchanged. The digest uses the [0.2.0 canonicalization](authoring-model.md#api-comparison-and-reproducibility), with every new property inside the clinical nodes and context included. Other array order, including unit and context order, remains significant. No source reconstruction participates in the check.

Both commands exit 0 on a pass and 2 on failure. For well-formed JSON read `stage`, `valid`, `diagnosticCount` and up to 100 code/path diagnostics. An invalid stage can prevent later checks. Malformed JSON or local I/O errors return a generic refusal. The public Java entry points are [ClinicalSamples.inspect and check](../../core/src/main/java/org/openehr/bridge/ClinicalSamples.java). [Bridge.validate](../../core/src/main/java/org/openehr/bridge/Bridge.java) accepts kind `authoring` for both definition versions. A sample alone cannot pass model-aware validation. Generated Java, TypeScript and .NET records transport values. Java validates relationships.

## How the clinical definition works

```mermaid
classDiagram
    ClinicalModel "1" *-- "1..64" CareNode
    CareNode "0..1" <-- "0..*" CareNode : parentId
    CareNode *-- "0..1" CareScope : owner
    CareNode --> CareNode : scopeId
    CareScope *-- "1..2" CareTimeRule
    CareNode *-- "0..1" CareCollection
    CareNode *-- "0..1" CareAbsence
    CareNode *-- "0..8" CareUnit
    CareNode *-- "0..1" CareCount
    ClinicalModel *-- AuthorItem : optional presentation
    ClinicalModel *-- AuthorBinding : explicit links
    ClinicalSample --> ClinicalModel : revision and digest
    ClinicalSample *-- "0..1024" CareOccurrence
    CareOccurrence --> CareNode : clinicalId
    CareOccurrence "0..1" <-- "0..*" CareOccurrence : parentId
    CareOccurrence *-- "0..1" CareContext : owner only
    CareOccurrence *-- "0..1" CareQuantity
```

### Scope and time

Every root owns a scope. An owner supplies `scope` with its own ID as `scopeId`. Descendants inherit their parent's exact scope, subject and timing, or explicitly start another scope. Timing is an authored classification of event, current or historical. No reference clock, elapsed-time threshold or clinical interpretation is inferred. The top-level `context` inventory must equal the union of the declared needs. Include subject, event time and occurrence identity, and include missingness when any field permits an empty state or reason.

Sample rows have unique IDs. Use the earlier **parent occurrence ID** and the expected clinical child ID. A repeated field inheriting a scope shares that occurrence's context. For separately timed repeats, make the repeated node a scope owner. Each occurrence of an owner must supply a unique event ID and a complete context. A child inheriting context cannot override it. Reference keys for respondent, performer, encounter, state, protocol and provenance are opaque local identifiers. Every declared key must be supplied. Undeclared keys fail. No identifier is dereferenced.

One sample has at most one distinct patient ID. A relative cannot use that ID. A respondent subject requires the declared respondent key and the same ID. A respondent may report for a patient or relative. These checks cannot verify identities, kinship, privileges, protocol content or provenance claims.

| Declaration | Accepted time | Refused example or consequence |
|---|---|---|
| `day`, zone `none` | `2024-02-29` | Invalid calendar dates, time components and offsets fail. A date has no inferred midnight. |
| `minute`, zone `offset` | `2024-10-27T02:30+02:00` | The same local time with `+01:00` is a different instant. Seconds would change the precision. |
| `second` or `millisecond`, zone `offset` | `2024-03-01T10:00:00Z` or `2024-03-01T10:00:00.000Z` | Require exactly the declared components. Missing offsets, unknown `-00:00`, leap seconds and offsets beyond ±14 hours fail. |

Use years 0001 through 9999. A point has only `at`. A bounded interval has `start` and `end`, must advance in time and declares both endpoint inclusions in the definition. Compare by calendar date or by instant. With `withinParent: true`, the enclosing scope must declare an interval of the same precision. A contained point cannot lie on an excluded boundary. A nested interval sharing that boundary must also exclude it. Only explicit containment triggers cross-event comparison.

Each owner declares `effective`. Declaring `recorded` additionally requires a separate point at second or millisecond precision. Neither may fill in for the other. No relative ordering is presumed. There is no time-zone database, local clock conversion, chronology verification, interval aggregation function or action workflow.

### Occurrence, collection and value are separate questions

1. Check each root's occurrence range. For every group occurrence, require the explicit `collectionPresent` flag.
2. An absent collection requires permission and zero children. Child minimums apply only when the collection is present. Check the total direct child count and each child's own occurrences for that particular parent. A null upper count means unbounded in the definition.
3. A field that occurs must carry exactly one state. An omitted optional field contributes no occurrence. It supplies no answer or absence code.

| Field content | Rule |
|---|---|
| `booleanValue: false`, `countValue: 0`, text or quantity | Require the declared type. Count limits are inclusive signed 32-bit integers supplied per field. A count is distinct from occurrence count. |
| `empty: true` | Only when `absence.allowEmpty` is true. No reason is implied. |
| `absentReason` | One explicitly listed system, version and code triple. The synthetic codes have no clinical mapping to a null flavour or external terminology. |
| Null, implicit empty, two states or a default | Refused. Text consisting only of whitespace, combining marks or selected invisible fillers also fails. |

The independent optional view uses the [existing binding rules](authoring-model.md#contract). A Boolean controller must supply an actual value and share the dependent field's clinical parent and scope. Every combination of these independent Boolean controls must leave enough available children to meet a present collection's minimum. Sample validation checks clinical constraints. It does not simulate a renderer or police hidden answers in a submitted form.

### Measurement constraints

Identify each allowed unit by case-sensitive system, version and code. Display symbols can coincide. Duplicate triples fail. Each domain can set inclusive or exclusive lower and upper limits. Decimal strings allow up to 12 whole and 10 fractional digits. A minus sign is permitted. Commas, exponents, whitespace and JSON numbers fail. No rounding, scaling, locale conversion, terminology lookup or unit conversion occurs.

Specify both precision and `precisionMode`, or neither. Exact scale three accepts `72.500` and rejects `72.5`. Maximum scale three accepts both. Zero forbids a decimal fraction. Omitting precision leaves only the transport grammar. The validator also rejects domains with no representable value. The [Nynorsk example](../../examples/clinical-models/paired-measurements.json) permits two to four events, separate domains for g and kg, and a mandatory field with an allowed coded reason. The values and limits are synthetic tests.

## Versioning, refusal and validation

The [explicit absence policy](../mappings/explicit-absence.md) maps the unmodified family-history model and sample in both directions. One selected alternative represents a clinical Boolean or a declared marker. The child’s versioned reason still requires a field occurrence. An absent collection has none. This policy changes neither the 0.3.0 schema nor the original writers.

The [synthetic interview](../mappings/family-interview.md) displays the four supported choices for each relative and keeps each occurrence tied to the index patient respondent. For a different context with two required fields and per-unit scale rules, see the [repeated measurement assessment](../research/repeated-details.md). The [review procedure for prior evidence](import-migration-review.md) keeps source revisions and the neutral definition separate.

[Full COMPOSITION review](../adr/0022-family-history-composition.md) adds a separate [execution contract](../../schemas/absence-execution.schema.json) for RM metadata. The neutral declarations do not acquire an openEHR subject type, composer or template identifier. The occurrence file binds the whole native instance by digest. Use the [complete record context](../../examples/absence-contexts/composition.json) only with the reviewed canonical JSON.

The [Bokmål example](../../examples/clinical-models/episode-review.json) and the Nynorsk example are explicit new author revisions. `author-diff` can compare them with their 0.2.0 predecessors by stable IDs. It classifies changes to scope, time, collection, absence, measurement and presentation. A changed ID appears as deletion and addition. Equality never establishes semantic equivalence. A 0.1.0 import or a 0.2.0 definition needs authored decisions for every new requirement. Changing the version string alone fails validation.

For an opt-in review of both directions, see [scoped mappings](../mappings/scoped-review.md). The original `author` command continues to locate unsupported policies and withhold both outputs for 0.3.0 in strict and extended modes. To review that refusal, run the following commands.

```sh
set -eu
umask 077
work=$(mktemp -d)
m=examples/clinical-models/paired-measurements.json
status=0
python3 -IB scripts/core.py author "$m" extended 2026-12-18 > "$work/result.json" || status=$?
test "$status" -eq 3
python3 -IB scripts/core.py verify-authoring "$m" "$work/result.json"
python3 -IB scripts/core.py explain-authoring "$m" "$work/result.json"
```

The Java reader accepts local regular files up to 1 MiB each, with bounded depth, no duplicate keys or external schema retrieval. The clinical graph retains the earlier 16-level limit. There are no endpoints, runtime expressions, live identifiers, automatic approvals or writes. Minimize access even to local review receipts.

## Reproduce the engineering checks

Run from the checkout root in the prepared [offline environment](../research/authoring-validation.md#reproduction).

```sh
python3 -IB scripts/clinical-schemas.py --check
python3 -IB scripts/core.py test
python3 -IB scripts/check-schemas.py -v
bash scripts/check-contracts.sh
python3 -IB validation/authoring/test_constraints.py -v
python3 -IB validation/authoring/verify.py --standards
```

[Clinical rules](../../core/src/test/java/org/openehr/bridge/ClinicalModelTests.java), [time](../../core/src/test/java/org/openehr/bridge/ClinicalTimeTests.java) and [unit](../../core/src/test/java/org/openehr/bridge/ClinicalMeasureTests.java) suites passed 439, 173 and 247 checks respectively on 18 December 2026. [Independent Python checks](../../validation/authoring/test_constraints.py) use Draft 2020-12, Decimal, dates, offset-aware comparisons and independent hashing to check selected outcomes against the CLI. All seven tests passed. Fifteen shape-valid adverse cases failed the intended clinical checks. All 17 transport fixtures survived Java, TypeScript with Node and .NET.

The Python test's `--report` prints proposed [evidence](../../validation/authoring/constraints.json) for inspection. It never replaces the file. Change the [schema generator](../../scripts/clinical-schemas.py) first when evolving the contracts. Regenerate with that script and [generate-contracts.py](../../scripts/generate-contracts.py), then inspect all differences. Preserve released versions.

The last verification command replays only the [earlier drafts](../research/authoring-validation.md). Follow the [separate standards and round-trip checks](../research/scoped-validation.md#reproduction) for the opt-in 0.3.0 mappings. Engineering tests cannot establish clinical validation.
