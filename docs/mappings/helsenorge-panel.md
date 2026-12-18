# Helsenorge review in the local workbench

Open **Helsenorge** in the [workbench](../../web/server/README.md). Use only synthetic files and answers. The panel calls the local [review engine](../../profiles/helsenorge/src/Helsenorge.java) for a subset of public SDF rules on FHIR R4 4.0.1. It has no connection to Helsenorge, no credentials and no submission path. **Review required** means a person still needs to examine the evidence. **Blocked** retains the findings and withholds a generated form.

## Try the consultation follow-up example

1. **Web Template** opens the synthetic [openEHR Web Template 2.3](../../examples/helsenorge/follow-up.json) in extended mode. The bridge projects it to R4, then applies the [supplied translation manifest](../../examples/helsenorge/translations.json). Choose **Bokmål**, **Nynorsk** or **English**. Each choice starts a fresh review and clears previous answers.
2. Compare the displayed language tag, canonical URL and business version. The [Bokmål](../../examples/helsenorge/nb/questionnaire.json) and [Nynorsk](../../examples/helsenorge/nn/questionnaire.json) titles are identical. Their contact questions and resource identities differ. The [English](../../examples/helsenorge/en/questionnaire.json) variant keeps the same item links. Bilingual review must cover meaning, constraints and answer options as well as labels.
3. Open **Findings** for the local policy version, date, severity, code and document location. Inspect **Readable report** for the digest trail. **Result JSON** preserves the full report. **Download draft** saves the generated Questionnaire when available. **Files** includes the exact input and translation manifest. Keep them together for replay.
4. Switch **Projection mode** to **Strict**. This policy withholds the draft while compatibility is unverified. The blocked report remains downloadable. Return to **Extended** to try the preview.

## Compare a response

In the Bokmål **Preview**, choose **Nei** for the contact question. **Download response** saves a local in-progress QuestionnaireResponse. Open **Response**, keep **Preview draft**, and choose **Check response**. The checker receives exactly that response and the selected Questionnaire. It preserves `false` separately from an unanswered Boolean. Expect `QR_LANGUAGE_UNAVAILABLE` and `QR_SUBJECT_UNAVAILABLE`. The preview supplies neither value.

Next choose **Follow-up example · Nynorsk** as the response source while keeping the Bokmål form. The mismatched language and versioned reference block the pair. To check an independent file, select **Upload R4 response** and choose a synthetic QuestionnaireResponse. **Response result** saves this separate report. It never changes the form review. Changing the response source, file or preview answers clears the previous response check.

The [workbench preview](workbench-renderer.md) uses a small local renderer with localized Boolean prompts, choice placeholders, required and safety text for exact `nb` and `nn` tags. The surrounding tools and other control messages use English. It does not run uploaded expressions or load external value sets. Its supported shapes differ from the [response checker](helsenorge-response.md). For example, a typed display unit alone cannot establish the UCUM evidence required by the pair check. A downloadable preview response can still be blocked.

**Check blank answers in the intended renderer.** The separate [Refero 26.0.14 browser exercise](../research/helsenorge-refero.md) found that the public component could initialize an unanswered Boolean to `false` before any interaction. Its fresh response also omitted the Questionnaire version and language. With a supplied response, some omitted items disappeared from the form. The Bridge preview starts unanswered (**Ikke besvart**, **Ikkje svart** or **Unset**) and uses the versioned canonical when available. Compare original bytes, answer presence and versioned links before relying on another renderer’s output. These local observations do not establish the behaviour of NHN’s deployed service.

## Review other synthetic inputs

| Workflow | How to try it |
|---|---|
| **Web Template** | Choose the upload option, supply the Web Template and a manifest bound to both the template and its projected Questionnaire, enter a listed language tag and choose **Create draft**. |
| **Questionnaire** | Choose the current workbench R4 form when available or upload a synthetic R4 Questionnaire. **Inspect form** checks it unchanged. Under **Response** you can check a supplied response against the same bytes. A blocked form withholds the pair check. |
| **Questionnaire** with **Apply translation manifest** | Try [source.json](../../examples/helsenorge/source.json) and [translations.json](../../examples/helsenorge/translations.json) with `nn`, then **Create draft**. Adding a newline to the source changes its digest and blocks reuse. The panel supplies no clinical translations of its own. For the R4 [ADL-derived form](../../examples/formats/generated/translated.json), apply [its matching manifest](../../examples/helsenorge/inspection-translations.json). |
| **Task / Bundle** | In the [attached example](../../examples/helsenorge/tasks/attached.json) inspect the three variants. **Task focus** marks the second form at `/entry/2/resource`. This identifies a reference without selecting a citizen’s language. Upload the [catalogue Task](../../examples/helsenorge/tasks/blankett-nummer.json) and choose **Inspect task** to see `TASK_CATALOGUE_UNRESOLVED`. See the [Task rules](helsenorge-tasks.md). |

All uploads are UTF-8 JSON. Use up to 256 KiB per form, Web Template, manifest or response and 1 MiB per Task or Bundle. Other reader limits can apply. The R4 release is fixed independently of the form’s business version. R4B and R5 workbench forms are unavailable as current inputs. The date comes from the active workbench and records a review run. Changing inputs or replacing the workbench model discards prior results. All edits remain in memory. Save any needed evidence before switching.

## Reproduce the browser checks

With the [workbench prerequisites](../../web/server/README.md) in place, run from the repository root.

```sh
npm run build --prefix web
npm run e2e --prefix web -- helsenorge.spec.ts
```

The [browser scenarios](../../web/e2e/helsenorge.spec.ts) exercise the local panel, file handling, language variants, model changes, blocked outputs and response checks. [Independent R4 and draft-profile validation](../research/helsenorge-validation.md) is separate. Neither the browser nor the public draft artifacts establish NHN acceptance, access rights, clinical safety or translation quality.
