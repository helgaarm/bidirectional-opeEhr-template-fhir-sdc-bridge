# Reviewing semantic connections in the workbench

Open **Semantic review** in the local workbench. Use synthetic definitions only. This page compares an independent FHIR R4 4.0.1 Questionnaire with EHRbase-style Web Templates 2.3. A proposed connection links one question to one value path. It neither transfers answers nor authorizes clinical use.

## Compare two cases

| Case | What to inspect | Expected result |
| --- | --- | --- |
| **Equipment** | Select each question and both target elements in turn. Open **Selectors and provenance** for the code versions, occurrence bounds, group scopes, source pointers and ConceptMap evidence. | Two eligible pairs out of four. The other two differ in type and occurrence bounds and the map points elsewhere. |
| **History** | Select both **Asthma** elements. Compare the code triples and template IDs. | Both score 100/100 for word overlap. Only personal history shares the question code. Family history is blocked with `NO_MAP`. |
| **Custom** | Upload the [equipment form](../../mappings/openehr/reuse-demo-questionnaire.json), [template](../../examples/poc/template.json) and [catalogue](../../examples/semantic/catalog.json) without the [ConceptMap](../../examples/semantic/concept-map.json). | Zero eligible pairs. Add the map in a new import to reproduce the equipment case. |

Selecting a row only changes the evidence in view. **Evidence & losses** shows exact input text, identifiers, locks, coverage and outstanding checks. Save **Discovery JSON** for the complete result with all candidates, quantities and exclusions. Inspect the original definitions for exact numeric precision. A readable browser preview can reformat JSON numbers.

**Simulate advice** runs the local [suggestion test double](semantic-advice.md) on a fresh discovery. It can suggest an eligible candidate or abstain. No model provider or external terminology service participates. Inspect the uncertainty for any suggested pair. **Download advice** saves the complete report. Simulation leaves every decision untouched.

## Prepare decisions

1. Select an eligible element. Inspect the subject, event, units, missingness, timing, repeat identity, terminology authority and evidence. Where evidence supports a reference, **Connect** marks the draft row `approved` for review only. Use **Reject** to decline a candidate. Decide each eligible alternative explicitly. A blocked pair has no decision controls.
2. Enter a rationale and a traceable evidence reference for every choice, including rejections. Use up to 512 plain-text characters per field without leading or trailing spaces. **Undo choice** restores pending status and keeps your notes.
3. Open **Decisions**. Select any listed pair to revisit it. Add the rule set ID, three-part version, reviewer ID and review date. The date must be on or after the catalogue effective date.
4. **Download draft** preserves unfinished work. Once all entries are filled, **Download decisions** saves the record for independent review. The browser checks basic completeness only. A fully filled record can still fail verification. Save your files before changing cases, opening another model or reloading. The editor keeps state in memory and cannot resume an exported draft.

## Verify a separate record

Obtain the reviewed decision file and a separately trusted SHA-256 from the reviewing process. Do not compute a trust value from an incoming file. In **Verify & export**, select the file, enter the 64 lowercase hexadecimal characters, then choose **Verify review**. Selecting another file clears the digest. Editing the digest clears any previous result. This operation uses the supplied file independently of the draft editor.

Java reproduces discovery, verifies the record and checks the whole template. Missing decisions, stale definitions and untrusted digests fail. A blocked receipt can identify rejected questions with no selected alternative, competing approvals, mixed templates or reuse conflicts. **Download receipt** preserves the result. After Java verifies the review, the browser checks the returned mapping bytes against the receipt’s mapping digest using Web Crypto. Only then does **Export mapping** offer those exact bytes. The software cannot authenticate the reviewer, prove how the digest was obtained or assess clinical equivalence. Keep discovery, exact inputs, decisions, digests, optional advice, receipt and mapping together in controlled storage.

### Reproduce a synthetic verification

In **Equipment**, use **Load test review** to load the [fictional decision record](../../examples/semantic/fixture-review.json) and the separate public test digest from the [CLI walkthrough](../tutorials/milestone7-semantic.md). Inspect the file before clicking **Verify review**. The exported bytes should match the [equipment reference](../../mappings/openehr/semantic-equipment-test.json). Change one digest character and verify again to see `UNTRUSTED_REVIEW`. Reusing the original review and public test digest in **Custom** without the ConceptMap gives `STALE_REVIEW`. This public test simulates the process and carries no reviewer authority.

## Input and test boundaries

Upload UTF-8 JSON files. Custom import can also include an available current Questionnaire or Web Template. Supply 1–8 templates, exactly matching the catalogue locks. The maximum size per definition or ConceptMap is 256 KiB. The catalogue and decision file each allow 1 MiB. Escaped request and response sizes, reader limits and the 512-pair cap can reduce practical capacity. See the [worker contract](workbench-operations.md) and [semantic review rules](semantic-review.md).

The [unit tests](../../web/src/review/model.test.mts) exercise draft isolation, required fields and receipt checks. The [browser tests](../../web/e2e/review.spec.ts) cover manual decisions, optional advice, exact fixture export, blocked alternatives and stale or untrusted reviews. These checks exercise the local bridge only.
