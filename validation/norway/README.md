# Review Norwegian CKM variants locally

Start with the [national CKM findings and direct links](../../docs/research/norwegian-ckm.md). The [archetype table](archetypes.tsv) covers 349 national and 93 remote entries. The [template table](templates.tsv) covers 75 national OETs. Use the `ckmExport` column for the exact REST asset. These are clinical modelling resources. No service profile, production use, terminology entitlement or translation approval is implied.

## Retrieve one source and review the Norwegian terms

On Linux, use Python 3.12, curl and a private directory outside the repository. Run from the checkout root. Only `acquire.py` contacts public sources. The default request downloads the exact [Arketyper-no archive](https://github.com/Arketyper-no/ckm/commit/9750bd16075543bd12827b8ec79c1a171deebe78). The checker rejects changes and never expands archive paths to disk.

```sh
set -eu
umask 077
work=$(mktemp -d)
no=validation/norway
python3 -IB "$no/acquire.py" --cache "$work"
python3 -IB "$no/ckm.py" --archive "$work/arketyper-no.tgz" \
  --cid 1078.36.2165 --language nb --output "$work/blood-pressure"
python3 -IB "$no/ckm.py" --archive "$work/arketyper-no.tgz" \
  --cid 1078.60.848 --output "$work/template"
```

The first selection writes the unmodified multilingual `original.adl` plus a private `review.json` with the explicit Bokmål dictionary. It reports 60 terms and two marked labels. Select `1078.36.2798` and `nn` for the incomplete Nynorsk example. Missing dictionaries fail. `no`, `nb` and `nn` are distinct. The second selection writes `original.oet` plus metadata and accepts no language option. Every destination must be new. Retain source attribution with private review files. Do not commit, log or redistribute them.

The [narrow reader](terms.py) counts distinct term keys in this snapshot, separately from constraint definitions. Quoted ODIN escapes stay intact. The term table can include technical concepts outside the active constraint graph. A marker is a leading asterisk and a trailing parenthesized language code. Neither the absence of markers nor key parity guarantees correct wording. The template columns `equal`, `different` and `absent` compare declared integrity values against the selected ADLs. [Historical candidates](history.tsv) stay unresolved.

## Verify the evidence

The first two commands use the checkout alone. CI runs these offline. The full source replay below separately checks all [38 pinned sources](sources.json), including mutable REST catalogue pages. A changed catalogue or regenerated archive must undergo a new review. Do not automatically replace pins. The mirror and individual downloads are distinct evidence.

```sh
python3 -IB "$no/ckm.py" --check
python3 -IB "$no/test_ckm.py" -v
python3 -IB "$no/acquire.py" --cache "$work" --all
python3 -IB "$no/ckm.py" --replay "$work"
```

For independent checks prepare the [Java reader cache](../../docs/tutorials/milestone4-formats.md), [SDK cache and offline validator](../../docs/tutorials/runtime-assessment.md). Set `COMPARISON_CACHE`, `BRIDGE_M2` and `POC_CACHE` to their absolute paths. Use the locked virtual environment, JDK 21 and a single-user host with runtime egress disabled after acquisition. The `--templates` option only needs the archive and seven OPT exports. It can run independently of `--all`. If the specification host is unavailable, use the [official release cache procedure](../reverse/README.md#verify-release-files-from-the-openehr-repository) with the `formats` scope before preparing the readers.

```sh
python3 -IB "$no/acquire.py" --cache "$work" --templates
# Disconnect before the remaining checks.
python3 -IB "$no/verify_archie.py" --archive "$work/arketyper-no.tgz" > "$work/verification.json"
cmp "$no/archie.json" "$work/verification.json"
python3 -IB "$no/verify_templates.py" --cache "$work" --output "$work/review"
```

The [Archie comparison](archie.json) records raw refusal and the diagnostic view without one leading byte-order mark. [Template checks](validation.json) compare OET schema errors, OPT validation, SDK readback, R4 projection losses and the HL7 validator results. `--output` is optional and writes the partial draft **with its full report and source evidence** to `partial-review.json`, plus the validation record. The validator tested only the Questionnaire object and synthetic refusal controls. Keep this draft out of care. The `--report` option prints new review metadata without exporting a draft or replacing the recorded evidence.

## Replay the OPT review

With the same verified caches, run the [comparison](verify_review.py) offline. It checks each original projection, strict refusal and opt-in draft. The [expected results](review.json) include only review metadata. `--output` requires a new private directory outside the checkout. Files are written only after the full replay matches.

```sh
python3 -IB "$no/verify_review.py" --cache "$work" --output "$work/opt-review"
python3 -IB -m unittest discover -s formats/opt -p 'test_*_review.py' -v
python3 -IB "$no/test_differentials.py" -v
```

Each CKM ID has a complete JSON envelope and a Markdown summary. Read the `questionnaire` member with its `canonical`, `manifest`, `report` and `evidence` siblings. The chemistry report contains no Questionnaire. The [analysis](../../docs/research/norwegian-ckm.md#opt-in-review-results) explains the withheld defaults, missing context and 42 warnings. No OET authoring compatibility or clinical acceptance follows from this exercise.

To reproduce the partial self-registration result alone, use the full option below. Verification replays the source bytes with the saved policy. A change to any source byte changes all review links. Keep the result and all derivatives private.

```sh
python3 -IB scripts/formats.py convert opt14 "$work/859.opt" --opt-review \
  --target 4.0.1 --mode extended --date 2026-12-18 --language nb > "$work/859-review.json"
cmp "$work/859-review.json" "$work/opt-review/1078.60.859.json"
python3 -IB scripts/formats.py verify opt14 "$work/859.opt" "$work/859-review.json"
python3 -IB scripts/formats.py explain opt14 "$work/859.opt" "$work/859-review.json"
```

Use `--report` on the comparison script to review a changed metadata proposal separately. Never refresh expectations automatically. For the seven pinned OPTs, compare the order, displays, local answer scope, missing siblings, defaults, constraints, negative controls and exact target hashes. The snapshot checker's literal name comparisons do not implement a general path language.

## Verify the private review package

The [chemistry and warning assessment](../../docs/research/norwegian-ckm.md#clinical-chemistry-safety-review) requires the same seven OPTs, the pinned archive and the three offline caches above. Use a private working directory on a trusted single-user Linux host. The full replay repeats the original conversion, XSD, SDK, XML inspection and HL7 checks. Do not supply any patient data. The option below writes only to a new directory outside the checkout after checking [all expected evidence](package-evidence.json).

```sh
umask 077
no=validation/norway
python3 -IB -m unittest discover -s "$no" -v
python3 -IB "$no/test_review_package.py" --hl7
python3 -IB "$no/verify_package.py" --cache "$work" --output "$work/private-review"
```

The first command uses only the checkout and installed libraries. The second exercises the pinned validator with synthetic definitions. The third runs the full comparison. Omit `--output` for verification alone. Use `--report` only to inspect proposed metadata separately after an intentional change. It never replaces expectations. Check the two conditional tenfold results, scope identities, exact original and new file hashes, all diagnostic locations and the positive and negative validator outcomes before accepting a change.

Start at the generated `README.md`. Confirm the final `package-evidence.json` exists and matches the committed record. Treat a missing manifest or hash mismatch as a failed export. Keep the directory private, with its original provenance and source attribution.

| Private files | Purpose |
|---|---|
| `1078.60.*.json` and matching Markdown summaries | Original review envelopes with the complete source and all losses. Read these first. |
| `1078.60.678.trace.json` | Candidate ancestry, alternative matches, competing name tests, omitted constraints and matched OET and OPT locations. No chemistry form is produced. |
| Other `*.trace.json` | Exact question and sibling references, unresolved local terms, dictionary scopes and the original coding warning paths. XML and option positions use one-based indexes. HL7 diagnostic indexes start at zero. |
| `Questionnaire-*.json` and `CodeSystem-*.json` | Separate review copies and private definitions. Resolve the system and version together using only these files. Do not send them to a terminology service or dereference any identifier. |
| `review.json` and `package-evidence.json` | Original and package checks. The latter records digests of every other file in the directory, plus the independent validation results and controls. |

The private copies are outside the conversion contract. The original envelope remains the input to `scripts/formats.py verify`. Never replace its target with a copy or reuse review links for patient data. Keep them out of the workbench, Git, remote validators and distribution bundles. The [package decision](../../docs/adr/0016-ckm-review-package.md) explains the reserved identifiers and blocked clinical scope.

## Compare the two chemistry revisions

The [history comparison](../../docs/research/norwegian-chemistry-defaults.md) is separate from both the seven-OPT replay and the original 38 sources selected by `--all`. Use a new private subdirectory of `$work` outside Git. Prepare Python 3.12 with the locked lxml wheel, JDK 21 and the [verified comparison cache](../../docs/tutorials/milestone4-formats.md) including the six XML schemas. Set `COMPARISON_CACHE` to its absolute path. For the number controls also put Node 24 and .NET SDK 10.0.405 on `PATH`.

```sh
set -eu
umask 077
no=validation/norway
work=$(mktemp -d)
python3 -IB "$no/acquire.py" --cache "$work/chemistry" --chemistry
# Disconnect before replay.
python3 -IB "$no/chemistry_history.py" --cache "$work/chemistry"
python3 -IB "$no/locale/schema_probe.py"
python3 -IB "$no/locale/check.py"
python3 -IB -m unittest discover -s "$no" -v
```

The [closed request inventory](chemistry-sources.json) covers revision metadata, status, the two OETs, OPT availability, language controls, required archetype lists, file-set URL responses and six ADL assets. A fresh acquisition verifies 19 HTTP 200 responses, two 400s and one 404 with pinned bodies. No returned URL is followed. Acquisition reuses existing matching files. Offline replay verifies their contents against the recorded requests. Only acquisition into a new directory retests HTTP status and request headers.

The two dependency lists arrived in different row orders across captures. For these lists only, the [comparison](chemistry_sources.py) checks the compact JSON bytes, five distinct expected IDs and the SHA-256 of all rows restored to first-capture order. Every other response requires byte identity. Neither check edits the saved input. Keep every response private, including metadata and error bodies. If a request fails, changes or begins to return a previously missing file, stop and review the new snapshot separately.

The [offline check](chemistry_history.py) requires the original package evidence, the request inventory and [redacted comparison](chemistry-history.json) to agree. Use `--report` only for separate inspection of proposed metadata. It never updates the evidence. The two locale scripts use invented tokens and no clinical models. CI runs those controls and synthetic regression tests. Reproducing this particular history requires the private downloads. No script writes a corrected template, selects a value or creates a form.

## Review question context privately

Use the [two-draft comparison](../../docs/research/norwegian-question-context.md) to examine 31 omitted elements in self-registration and SYSVAK. Use the same locked environment and caches as for [the original package](#verify-the-private-review-package). Prepare the optional screen check before disconnecting with Node 24, `npm ci --prefix web` and a local Chromium executable. The comparison itself requires no browser.

```sh
set -eu
umask 077
no=validation/norway
work=$(mktemp -d)
python3 -IB "$no/acquire.py" --cache "$work" --templates
# Disconnect before replay. Keep the source files and both output directories private.
python3 -IB -m unittest discover -s "$no"
python3 -IB "$no/test_review_package.py" --hl7
python3 -IB "$no/verify_package.py" --cache "$work" --output "$work/private-review"
python3 -IB "$no/verify_context.py" --cache "$work" --package "$work/private-review" --output "$work/context"
cmp "$no/context-evidence.json" "$work/context/context-evidence.json"
BRIDGE_CHROMIUM=/usr/bin/chromium node "$no/check_pages.mjs" "$work/context"
```

An existing verified cache and complete original private package can be reused. Start at the `verify_context.py` step in that case. Omit `--output` for a full check without writing files. Use `--report` separately to inspect proposed redacted metadata after a deliberate change. An export requires an exact match to [the checked-in record](context-evidence.json) and a new directory outside the checkout. The manifest is written last. Discard any incomplete export.

Read the private `README.md` first. Open `1078.60.859.html` for self-registration or `1078.60.900.html` for SYSVAK on the same offline host. Check the group and adjacent notes, then inspect the matching `*.context.json` trace and the original envelope before interpreting an omission. The static pages cannot accept responses. The optional [browser test](check_pages.mjs) checks the locked page and Questionnaire bytes, item order, visible counts, disabled interactions, absence of requests and width at 1280, 360 and 720 pixels. It also tests A4 generation in memory.

Keep the pages, traces, drafts and dictionaries outside Git and all online services. None of the review links may be used for clinical data. A passing validator cannot establish that a note belongs beside a particular question. See [ADR 0017](../../docs/adr/0017-ckm-question-context.md) for the additional checks.
