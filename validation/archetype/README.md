# Draft ADL2 entry archetypes

The [export command](../../scripts/reverse-archetype.py) builds an unmanaged **EVALUATION draft for review** from a replayed generic storage proposal. Each artefact covers just the entry subtree. Keep the original R4 Questionnaire, reverse result and loss report alongside it. The OPT and ADL are parallel projections of the same proposed graph. No template compiler or server deployment was tested.

## Results on 2026-12-18 UTC

| Synthetic R4 input | Reverse result | Draft | Archie evidence | Objects | Local terms |
| --- | --- | --- | --- | ---: | ---: |
| [Medication intake](../../examples/reverse/inputs/medication-intake.json) | [Envelope](../../examples/reverse/generated-intake.json) | [intake.adls](intake.adls) | [intake.json](intake.json) | 12 | 8 |
| [Intake with constraints](../../examples/reverse/inputs/intake-constraints.json) | [Envelope](../../examples/reverse/generated-complex.json) | [complex.adls](complex.adls) | [complex.json](complex.json) | 10 | 7 |

Both passed Archie syntax, archetype and RM checks without warnings. Re-serialising the parsed object with the same ordering convention reproduced the exact bytes. The [separate Ehrtslib parser](check.mjs) accepted both saved drafts without diagnostics and matched all 22 objects and 15 local terms to the two canonical entry trees. The complex example illustrates omissions. Its second CLUSTER retains only the count question. The length-constrained text question and unsupported controls remain outside the entry. A successful readback says nothing about clinical equivalence or the safety of an omitted item.

## Meaning and limits

* The [storage policy](../../mappings/openehr/r4-generic-storage.json) proposes EVALUATION, ITEM_TREE, CLUSTER and ELEMENT with DV_TEXT, DV_BOOLEAN, DV_COUNT or DV_QUANTITY. There is no clinical approval for the entry role, terminology, missingness, scales, units, subject or timing. Count and quantity carry only RM type constraints. FHIR string and text share DV_TEXT. UI behaviour, source codes, expressions and unsupported fields stay in the reverse result.
* The ADL header uses `adl_version=2.0.6`, `rm_release=1.1.0` and `generated`. The scoped identifier uses the first 16 hex characters of the Questionnaire byte digest and the local version `v0.1.0`. This prefix is a convenience for these examples. Check the full SHA-256 values in the description for the source, canonical graph and emitted OPT. The generator writes `unmanaged`, `draft`, its own tool name and review purpose. It supplies no publishing organisation, clinician, licence or release approval.
* The OPT version suffix `.v0` identifies the same draft concept at major-version granularity. ADL2 object IDs count in preorder from `id1`, including single-value nodes. A term's description points to the corresponding local `atNNNN` identifier **within the EVALUATION** of the paired OPT. These are structural references. No external terminology mapping was made. Single DV nodes need no invented rubric.
* COMPOSITION and its `content` constraint belong to the OPT. Within the entry, object occurrences, attribute existence and ordered collection cardinality are separate checks. Gaps left by removed form siblings preserve relative order. A present CLUSTER must have at least one item. A user skipping all optional children may require additional modelling.
* English, Norwegian Bokmål and Norwegian Nynorsk use `en`, `nb` and `nn` respectively. The draft copies one source language and generates the review text in that language. It refuses control characters and line or paragraph separators in ADL labels because the serializer also emits labels as line comments.

## Reproduce

Use Linux, Python 3.12 and JDK 21 with its compiler module. The [seven-JAR core](../../core/dependencies.sha256) and the [Java comparison classpath](../../comparison/java/runtime.tsv) run in separate processes. Set `BRIDGE_M2` to the core repository and `COMPARISON_CACHE` to a private comparison cache outside the checkout. Acquire only missing dependencies once. A cache already prepared by the OPT checks also contains the comparison JARs.

```sh
export BRIDGE_M2="${BRIDGE_M2:-.cache/m2}"
export COMPARISON_CACHE="${COMPARISON_CACHE:-$(realpath -m ../bridge-comparison-cache)}"
python3 scripts/core.py --m2 "$BRIDGE_M2" --fetch classpath >/dev/null
python3 scripts/comparison-java.py --fetch
```

Run from the repository root offline. Omitting `--test` writes only the draft to stdout. The test option writes observations and runs all four negative controls. Verify a successful exit before using redirected output.

```sh
set -eo pipefail
for pair in medication-intake:intake intake-constraints:complex; do
  source_file="examples/reverse/inputs/${pair%:*}.json"
  name="${pair#*:}"
  result="examples/reverse/generated-$name.json"
  python3 scripts/reverse-archetype.py "$source_file" "$result" |
    diff -u "validation/archetype/$name.adls" -
  python3 scripts/reverse-archetype.py --test "$source_file" "$result" |
    diff -u "validation/archetype/$name.json" -
done
```

For the optional independent parser use Node 24 and GNU tar. Install the locked compiler and acquire the comparison archive once. The last command runs offline, checks the archive digest, extracts a fresh copy to temporary storage and transpiles only the parser dependency tree with TypeScript 5.9.3. The direct Node type transform retained a type-only `Token` import, so this check uses the compiler with `--noCheck`. It measures runtime behaviour.

```sh
npm ci --prefix contracts/typescript --ignore-scripts --no-audit --no-fund
bash comparison/typescript/prepare.sh
node validation/archetype/check.mjs
```

## Validation boundaries

1. The wrapper snapshots two regular local files, each at most 1 MiB. It requires successful core `verify-reverse` replay against the source before starting the [internal AOM writer](Draft.java). Only extended generic proposals with a review result and a draft OPT are eligible. Altering a clinical label in the first envelope and supplying the strict result with its original input both produced no ADL.
2. Archie 3.13.0 constructs an AuthoredArchetype, serialises it, reparses with the reflection-based Archie RM and runs ArchetypeValidator. Validation must yield a flattened model without diagnostics. A separate traversal checks the parsed differential model against the replayed labels, IDs, containment, order, RM classes and intervals. There is no external BMM, terminology service, clinical corpus, specialised parent or instance validation.
3. Archie omits its default ordered flag when serialising lists. Ehrtslib left the omitted flag unspecified in an initial probe. The writer adds the explicit `ordered` keyword only to the generated `items` constraint lines before parsing and after re-serialisation. The independent parser checks that flag and interprets an omitted `unique` flag as false. It also checks provenance, local aliases, terms and limits. This is independent parser evidence on the two saved examples. Formal RM validation is from Archie.
4. Each `--test` invocation removes the header to trigger a syntax error, substitutes ITEM_TREE for an ELEMENT value to trigger `VCORMT`, and removes a referenced term to trigger `VATID`. Switching a value to another legal datatype passes the RM validator and fails the comparison to the proposed graph. The report never includes raw parser diagnostics.

## Sources and rights

Published openEHR AM Release 2.3.0, retrieved 2026-12-18, provides the basis for this narrow ADL2 dialect. See [ADL2 §§4.3, 7.2, 7.5 and 7.13](https://specifications.openehr.org/releases/AM/Release-2.3.0/ADL2.html) for multiplicity, node codes, files, header and local terms, [AOM2 §§3.4 and 8](https://specifications.openehr.org/releases/AM/Release-2.3.0/AOM2.html) for metadata and validation, and [Identification §6.2](https://specifications.openehr.org/releases/AM/Release-2.3.0/Identification.html) for initial unmanaged versions. The [source ledger](../../docs/research/evidence/openehr-sources.tsv) records retrieval dates and digests. Parser success does not establish full AM 2.3.0 conformance.

The [Archie 3.13.0 artefacts](https://repo.maven.apache.org/maven2/com/nedap/healthcare/archie/) and [Ehrtslib 0.24.0 archive](../../comparison/typescript/source.json) are pinned by the executed comparisons. Both declare Apache-2.0, as does the [TypeScript compiler](../../contracts/typescript/package-lock.json). The larger Java classpath includes other licence terms. Review the [Java dependency inventory](../../docs/comparison/java.md) and [Node dependency evidence](../../docs/comparison/typescript.md) before distribution. No external library, RM schema, terminology pack or third-party clinical model is copied into these snapshots.
