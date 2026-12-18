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

For independent checks prepare the [Java reader cache](../../docs/tutorials/milestone4-formats.md), [SDK cache and offline validator](../../docs/tutorials/runtime-assessment.md). Set `COMPARISON_CACHE`, `BRIDGE_M2` and `POC_CACHE` to their absolute paths. Use the locked virtual environment, JDK 21 and a single-user host with runtime egress disabled after acquisition. The `--templates` option only needs the archive and seven OPT exports. It can run independently of `--all`.

```sh
python3 -IB "$no/acquire.py" --cache "$work" --templates
# Disconnect before the remaining checks.
python3 -IB "$no/verify_archie.py" --archive "$work/arketyper-no.tgz" > "$work/verification.json"
cmp "$no/archie.json" "$work/verification.json"
python3 -IB "$no/verify_templates.py" --cache "$work" --output "$work/review"
```

The [Archie comparison](archie.json) records raw refusal and the diagnostic view without one leading byte-order mark. [Template checks](validation.json) compare OET schema errors, OPT validation, SDK readback, R4 projection losses and the HL7 validator results. `--output` is optional and writes the partial draft **with its full report and source evidence** to `partial-review.json`, plus the validation record. The validator tested only the Questionnaire object and synthetic refusal controls. Keep this draft out of care. The `--report` option prints new review metadata without exporting a draft or replacing the recorded evidence.
