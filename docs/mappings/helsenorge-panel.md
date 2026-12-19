# Helsenorge review in the local workbench

Open **Helsenorge** in the [workbench](../../web/server/README.md). Use only synthetic files and answers. The panel calls the local [review engine](../../profiles/helsenorge/src/Helsenorge.java) for a subset of public SDF rules on FHIR R4 4.0.1. It has no connection to Helsenorge, no credentials and no submission path. **Review required** means a person still needs to examine the evidence. **Blocked** retains the findings and withholds a generated form.

## Try the consultation follow-up example

1. **Web Template** opens the synthetic [openEHR Web Template 2.3](../../examples/helsenorge/follow-up.json) in extended mode. The bridge projects it to R4, then applies the [supplied translation manifest](../../examples/helsenorge/translations.json). Choose **Bokmål**, **Nynorsk** or **English**. Each choice starts a fresh review and clears previous answers.
2. Compare the displayed language tag, canonical URL and business version. The [Bokmål](../../examples/helsenorge/nb/questionnaire.json) and [Nynorsk](../../examples/helsenorge/nn/questionnaire.json) titles are identical. Their contact questions and resource identities differ. The [English](../../examples/helsenorge/en/questionnaire.json) variant keeps the same item links. Bilingual review must cover meaning, constraints and answer options as well as labels.
3. Open **Findings** for the local policy version, date, severity, code and document location. Inspect **Readable report** for the digest trail. **Result JSON** preserves the full report. **Download draft** saves the generated Questionnaire when available. **Files** includes the exact input and translation manifest. Keep them together for replay.
4. Switch **Projection mode** to **Strict**. This policy withholds the draft while compatibility is unverified. The blocked report remains downloadable. Return to **Extended** to try the preview.

The browser checks the SHA-256 digest of each supplied file against the report, even for blocked results. For a generated draft it also checks the exact Questionnaire bytes, requested language and unreviewed translation status. A mismatch prevents display and download of the result. These checks cannot establish that a translation conveys the intended clinical meaning.

During a Web Template projection, the panel checks the [conversion notice](../specifications/conversion-warning.md) on the service report and on its embedded projection. It shows one message using the requested language, with English as fallback. The verified report stays in English. A source can fail before a projection exists. Localizing a FHIR Questionnaire alone does not trigger this notice. The [display strings](../../contracts/conversion-warning-display.json) belong to the bridge, independently of Helsenorge profiles or Norwegian terminology.

## Compare a Structor export

Open **Authoring**. The panel compares saved files from the [offline Structor mapper exercise](../research/helsenorge-structor.md). It does not run Structor or connect to a service. These checks concern the Helsenorge authoring workflow. Other Norwegian form workflows may use different language, identity and access policies.

1. **Missing language variants** starts with `nb`, `nn` and `en`. The export contains just `nb`. Find both source locations under `AUTHORING_VARIANT_MISSING`. The Bokmål draft also lost `experimental` and gained `meta.security`. An editor default cannot grant access.
2. Try **Regional language tags** and **Mixed form versions**. Both exports contain three variants. Compare the findings for technical names and version changes. Preserve the exact form version originally administered with each response.
3. Compare **Same code in two systems** with **Distinct option codes**. Only the first pair shows a display collision. Both lost an initial selection in two translations. Review system, version, code, display and default together.
4. To check your own synthetic pair, select **Upload two files**. For **Original file**, choose the exact input to the editor. For **Re-exported file**, choose its output. Each can be a Questionnaire or a Structor `searchset` Bundle under the [authoring rules](helsenorge-authoring.md). Choose **Compare files**. Changing either file clears the comparison. Try the same [regional input](../../examples/helsenorge/authoring/regional-input.json) in both fields to see **Review required**.

**Findings** shows both file digests and available language tags. The browser checks each SHA-256 against the exact input bytes. Repeated codes share one explanation with every location listed. `source` refers to the original, `reExport` to the edited file. Save **Result JSON** for the complete report in engine order and both inputs under **Files**, even when blocked. Treat files and digests as sensitive.

Authoring produces no replacement form, response or approval. If a subform was copied, preserve its original definition, version, digest and item references separately. An assembled form alone cannot establish its origin. Use **Task / Bundle** for a Task and its attached collection. A Structor searchset contains no Task.

## Compare a response

In the Bokmål **Preview**, choose **Nei** for the contact question. **Download response** saves a local in-progress QuestionnaireResponse. Open **Response**, keep **Preview draft**, and choose **Check response**. The checker receives exactly that response and the selected Questionnaire. It preserves `false` separately from an unanswered Boolean. Expect `QR_LANGUAGE_UNAVAILABLE` and `QR_SUBJECT_UNAVAILABLE`. The preview supplies neither value. `QR_BOOLEAN_INTENT_UNVERIFIED` reminds you that a stored Boolean alone cannot prove a deliberate answer.

Next choose **Follow-up example · Nynorsk** as the response source while keeping the Bokmål form. The mismatched language and versioned reference block the pair. To check an independent file, select **Upload R4 response** and choose a synthetic QuestionnaireResponse. **Response result** saves this separate report. It never changes the form review. Changing the response source, file or preview answers clears the previous response check.

The [workbench preview](workbench-renderer.md) uses a small local renderer with localized Boolean prompts, choice placeholders, required and safety text for exact `nb` and `nn` tags. The surrounding tools and other control messages use English. It does not run uploaded expressions or load external value sets. Its supported shapes differ from the [response checker](helsenorge-response.md). For example, a typed display unit alone cannot establish the UCUM evidence required by the pair check. A downloadable preview response can still be blocked.

**Check blank answers in the intended renderer.** The [historical Refero 24.1.2 and current 26.0.14 browser exercise](../research/helsenorge-refero.md) found that both versions could initialize an unanswered Boolean to `false` before any interaction. With the Bokmål form, select **Refero example · Untouched form** under **Response** and choose **Check response**. This loads a [saved synthetic response](../../examples/helsenorge/authoring/fresh-response.json). The unversioned Questionnaire reference blocks the pair. The response also lacks language.

For comparison, in **Preview**, leave the Boolean at **Ikke besvart**, enter only a synthetic comment and check **Preview draft**. Look for `QR_BOOLEAN_UNANSWERED`. The workbench starts unanswered and uses the versioned canonical when available. Keep the original response and verify the administered form and evidence of deliberate answers separately. These local observations do not establish the behaviour of NHN’s deployed service.

## Review other synthetic inputs

| Workflow | How to try it |
|---|---|
| **Web Template** | Choose the upload option, supply the Web Template and a manifest bound to both the template and its projected Questionnaire, enter a listed language tag and choose **Create draft**. |
| **Questionnaire** | Choose the current workbench R4 form when available or upload a synthetic R4 Questionnaire. **Inspect form** checks it unchanged. Under **Response** you can check a supplied response against the same bytes. A blocked form withholds the pair check. |
| **Questionnaire** with **Apply translation manifest** | Try [source.json](../../examples/helsenorge/source.json) and [translations.json](../../examples/helsenorge/translations.json) with `nn`, then **Create draft**. Adding a newline to the source changes its digest and blocks reuse. The panel supplies no clinical translations of its own. For the R4 [ADL-derived form](../../examples/formats/generated/translated.json), apply [its matching manifest](../../examples/helsenorge/inspection-translations.json). |
| **Task / Bundle** | In the [attached example](../../examples/helsenorge/tasks/attached.json) inspect the three variants. **Task focus** marks the second form at `/entry/2/resource`. This identifies a reference without selecting a citizen’s language. Upload the [catalogue Task](../../examples/helsenorge/tasks/blankett-nummer.json) and choose **Inspect task** to see `TASK_CATALOGUE_UNRESOLVED`. See the [Task rules](helsenorge-tasks.md). |

All uploads are UTF-8 JSON. Use up to 256 KiB per form, Web Template, manifest, response or authoring file, including searchsets. **Task / Bundle** permits 1 MiB. Other reader limits can apply. The R4 release is fixed independently of the form’s business version. R4B and R5 workbench forms are unavailable as current inputs. The date comes from the active workbench and records a review run. Changing inputs or replacing the workbench model discards prior results. All edits remain in memory. Save any needed evidence before switching.

## Reproduce the browser checks

With the [workbench prerequisites](../../web/server/README.md) in place, run from the repository root.

```sh
npm run build --prefix web
npm run e2e --prefix web -- helsenorge.spec.ts
```

The [browser scenarios](../../web/e2e/helsenorge.spec.ts) exercise the local panel, both authoring inputs, rejection of a mismatched digest, language variants, model changes, blocked outputs and response checks. [Independent R4 and draft-profile validation](../research/helsenorge-validation.md) is separate. Neither the browser nor the public draft artifacts establish NHN acceptance, access rights, clinical safety or translation quality.
