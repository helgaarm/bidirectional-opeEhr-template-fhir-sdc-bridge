# Review Helsenorge R4 forms locally

Use synthetic models and answers only. The [profile](../mappings/helsenorge.md) prepares draft variants for human review against public Helsenorge documentation. It cannot send a Task, authorize access, verify a citizen or certify an NHN submission. The [source definitions have known errors](../research/helsenorge-validation.md).

## In the workbench

[Start the loopback workbench](../../web/server/README.md) and open **Helsenorge**. Select **Bokmål**, **Nynorsk** or **English**. Inspect the form identity, **Findings** and **Files**. Try an unanswered field, then choose **Nei**. Download the response, revisit **Response** and check the draft against the selected version. Load the example in another language to see the refusal. The [panel guide](../mappings/helsenorge-panel.md) explains upload, inspection and the Task view.

![Helsenorge review showing the Bokmål form with a separate unanswered option, version, findings and draft export](images/helsenorge.png)

The preview starts unanswered. Some renderers can change that state before the first interaction. Check [the Refero results](../research/helsenorge-refero.md). Keep a blank separate from a negative answer. Review terminology, wording, interpretation, identity, authority and behaviour with qualified reviewers.

## Reproducible CLI

Use Bash in the repository root, Java 21, Python 3.12 and curl. First acquire the [locked core dependencies](developer-onboarding.md). After this step, the review CLI works offline. A private directory holds the example outputs.

```bash
umask 077
python3 scripts/core.py --fetch build
work="$(mktemp -d)"
forms=examples/helsenorge
review=(--release 4.0.1 --mode extended --date 2026-12-18)
for language in nb nn en; do
  cmd=(python3 scripts/helsenorge.py project "$forms/follow-up.json"
       --mapping "$forms/translations.json" --language "$language" "${review[@]}")
  "${cmd[@]}" > "$work/$language.report"
  "${cmd[@]}" --verify "$work/$language.report" --output markdown > "$work/$language.md"
  "${cmd[@]}" --verify "$work/$language.report" --output questionnaire > "$work/$language.json"
  cmp "$work/$language.json" "$forms/$language/questionnaire.json"
  python3 scripts/helsenorge.py response "$work/$language.json" \
    --response "$forms/$language/response.json" "${review[@]}" > "$work/$language.pair"
done
```

The [Web Template](../../examples/helsenorge/follow-up.json) projects four nodes. All six upstream loss findings remain visible. The [manifest](../../examples/helsenorge/translations.json) supplies wording, IDs and versions. Each result adds warnings for bilingual review, Boolean absence and the unverified draft profile. The QR fixtures explicitly supply the administered language and omit subject. The preview leaves both unknown. The [response report](../mappings/helsenorge-response.md) never copies answer values.

### Independent definition, ADL2 and Task

```bash
python3 scripts/helsenorge.py inspect "$work/nb.json" "${review[@]}"
python3 scripts/helsenorge.py localize "$forms/independent/contact.json" \
  --mapping "$forms/independent/translations.json" --language nn "${review[@]}" > "$work/contact.report"
python3 scripts/helsenorge.py localize examples/formats/generated/translated.json \
  --mapping "$forms/inspection-translations.json" --language nb "${review[@]}" > "$work/inspection.report"
python3 scripts/helsenorge.py task "$forms/tasks/attached.json" "${review[@]}" --output markdown
```

The [independent form](../../examples/helsenorge/independent/contact.json) keeps an exact coded condition. Only the wording and supplied identity or lifecycle fields change. The [ADL2 projection](../../examples/formats/generated/translated.json) carries translations from the [original synthetic archetype](../../formats/adl/inspection.adls). Four primitive translation objects move into the result manifest. Rebuild upstream with [the format checks](milestone4-formats.md). The separate [workshop Task](../mappings/helsenorge-tasks.md) points to the second supplied form. Its focus does not establish language preference.

### Expected refusals

```bash
python3 scripts/helsenorge.py response "$work/nb.json" \
  --response "$forms/nn/response.json" "${review[@]}" --output markdown
python3 scripts/helsenorge.py project "$forms/follow-up.json" \
  --mapping "$forms/translations.json" --language nb --mode strict --release 4.0.1 --date 2026-12-18
```

Both commands exit 2 and return blocked reports. The first reports a versioned canonical mismatch and a language mismatch. The second withholds projection. Adding even one newline to a saved report causes `--verify` to refuse replay. Keep the original compact bytes.

| CLI choice | Contract |
|---|---|
| `project` or `localize` | Require `--mapping` and `--language`. Only an unblocked extended result may use `--output questionnaire`. |
| `inspect`, `response` or `task` | Inspect the supplied Q, Q with `--response` QR, or Task or collection. Diagnostic only. |
| Common options | Required `--release 4.0.1`, `--mode strict` or `extended` and `--date YYYY-MM-DD`. Default `--output report` is compact JSON. Use `markdown` for readable findings. Optional `--verify REPORT` first checks the complete saved JSON bytes. |
| Exit status | 0 review, 2 blocked report, 3 invalid invocation/input file, failed verification or refused export. Build or process failure can exit 1. Never consume a failed target. |

See [Java, Node.js and .NET examples](../../examples/helsenorge-clients/), [loopback operation fields](../mappings/workbench-operations.md) and [independent tests](../research/milestone9-validation.md).

## Compare a Structor export

Use this action only for Helsenorge authoring. A Norwegian language tag, Norwegian OID or no-basis profile never selects it. Keep both original files, including the language variants. From the repository root run the following with the core already built.

```bash
cases=examples/helsenorge/authoring
python3 scripts/helsenorge.py authoring "$cases/short-input.json" \
  --re-export "$cases/short-output.json" --release 4.0.1 --mode extended \
  --date 2026-12-18 --output markdown
```

Expect exit 2. Only one of three variants survived. The report locates two missing languages and an added access classification. Repeat with `regional-input.json` and `regional-output.json` to see how all translations can survive while technical names and access metadata change. The [authoring specification](../mappings/helsenorge-authoring.md) explains the other examples, including colliding codes in different systems. Keep any module provenance and translation approvals outside the editor.

Try the [captured fresh response](../../examples/helsenorge/authoring/fresh-response.json) with the original Bokmål form using `response`. Expect a missing version in the reference and a warning about Boolean intent. The [HL7 checks](../research/helsenorge-validation.md) explain how the same pair can pass base validation. No comparison authorizes clinical extraction or dispatch.
