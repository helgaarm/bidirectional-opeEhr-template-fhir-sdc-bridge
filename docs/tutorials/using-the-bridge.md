# Using the openEHR–FHIR SDC Bridge

**[Watch the workbench demo (MP4, 6:22)](../media/workbench-demo-nb.mp4?raw=true)** · [Chapter guide and subtitles](../media/README.md)

The video has Norwegian narration and captions. Start at 00:58 for **Measurement notes** or 03:20 to reopen a mapping package and convert a completed response.

[Build and start the workbench](../../web/server/README.md#build-and-start). Open the exact loopback address printed by the server. Work locally with synthetic examples only. The examples need no account or connection to a health record.

| I want to… | Start here |
|---|---|
| Convert a completed record or response | **Help → Start mapping demo → Measurement notes**. [Run a trial](#try-a-completed-response) or follow the [Norwegian demo](workbench-demo.md). |
| Connect existing definitions or resume a mapping | **Mapping set → Start empty** or **Open a saved package**. [Register directions and fields](workbench-mapping.md). |
| Design a form or template from one definition | **Model library → Vital signs** or **Measurement notes**. [Try both directions](#try-both-directions). |

## Try a completed response

1. Choose **Mapping set → Measurement notes**. The two registered routes bind the [Questionnaire](../../examples/data/measurements/questionnaire.json) to one specific openEHR template. The same title in **Model library** opens the form definition on its own.
2. Set **Active route** to **QR → TP**. Choose **Report → Check plan**. When **Plan ready** appears, choose **Load test inputs → Run trial**. This loads a [completed response](../../examples/data/measurements/response.json) and [explicit context](../../examples/data/measurements/context.json). The context supplies the composer and event time.
3. In **Source & target**, compare the response with **Trial output · composition**. Look for `171.20` cm and a step count of zero on the first reading. The second reading has no step count. Save the exact output and **Trial receipt** under **Export** before starting another test.
4. Choose **Round trip → Run instance round trip**. This runs both legs, passing the newly created COMPOSITION into the return conversion. The built-in example supplies context for each leg. A pass covers the tested values, order and context. Clinical approval and independent validation remain separate.
5. Save the files you need before changing routes. Select **TP → QR** under **Active route**. Repeat **Report → Check plan → Load test inputs → Run trial** to start with a [COMPOSITION](../../examples/data/measurements/composition.json) and produce a QuestionnaireResponse.

**Export → Mapping package** saves definitions, routes and bindings for reopening. Keep inputs, context, trial outputs and receipts separately. **Form preview** produces an in-progress response. The two [supported instance agreements](../mappings/clinical-data.md) require completed answers.

See the [mapping guide](workbench-mapping.md) for one-way revisions, grouped trials and blocked results. For XML and receipt replay, [prepare the local tools](milestone5-data.md#prepare-the-local-tools) and follow the [command-line walkthrough](milestone5-data.md#inspect-a-round-trip).

## Try both directions

These steps convert model definitions. Save your mapping package before switching to an example in **Model library**.

![Choose a template or Questionnaire, map its fields via a neutral model, review meaning, units and losses, then save the draft and report. If blocked, resolve the reasons in the report.](images/using-the-bridge.png)

1. **openEHR to FHIR.** Start with **Vital signs** in **Extended** mode. In **Mapping** select **Systolic pressure**. The Web Template describes a quantity in `mm[Hg]`. The R4 Questionnaire offers an optional quantity. The form alone cannot enforce that unit, the range or the precision. A person entering a different unit could still complete that question.
2. **Look inside the bridge.** In **Source & target** open **Compare with source** and choose **Canonical model**. Follow the link between a clinical node and the form item. Then open **Report**. For example, **Body position** survives as metadata only. A projected field count cannot tell you whether the question retains its meaning.
3. **Save the evidence.** In **Export** save **FHIR Questionnaire** and **Complete result**, and keep the source. Do this before switching models or rerunning. Try **Configure → Strict → Convert** on the same example. The unresolved constraints now prevent export of a Questionnaire. Keep the report and resolve the reasons before retrying.
4. **FHIR to openEHR.** Return to **Extended** mode. In **Model library** select **Measurement notes**. Follow `height` to the `DV_QUANTITY` in a repeating `CLUSTER`. Export **Draft operational template** and the complete result. The generic `EVALUATION` is a proposal for storing answers. A modeller still needs to decide whether it fits the clinical use.

[Inspect individual mappings, imports and round trips](milestone8-workbench.md). To bring your own synthetic model, use **Import**, confirm the format and release and choose **Check input** before conversion. Validate the exported artifact independently. A successful structural check cannot establish clinical equivalence.

## What passes through the middle?

```mermaid
flowchart TB
  subgraph Models["Model design"]
    direction LR
    T["openEHR template"] <--> M["Clinical structure, form items<br/>and their bindings"] <--> Q["FHIR Questionnaire"]
  end
  subgraph Data["Answered data · supported cases only"]
    direction LR
    C["openEHR Composition"] <--> V["Typed answers + versioned<br/>mapping and context"] <--> R["FHIR QuestionnaireResponse"]
  end
  M --> Review["Read the report and warning<br/>Compare source and target"]
  V --> Review
  Review -->|Target available| Save["Keep draft, source and report<br/>Validate and review"]
  Review -->|Blocked| Stop["Keep report<br/>Resolve missing or incompatible details"]
```

Single-model conversion uses the [0.1.0 canonical model](../specifications/canonical-model-v1.md). The [0.3.0 clinical model](../specifications/clinical-model.md) has a separate, narrower review path for context, time, absence and measurements. Try **Family history → Load reviewed example → Review answers → Download review**. Check who answered and which relative each answer describes. A negative answer, a withheld answer and absent details have different meanings. [Inspect that example](../mappings/family-interview.md).

## If you integrate the bridge

Read the status, losses and validation findings separately. The [review warning](../specifications/conversion-warning.md) is a FHIR `OperationOutcome` in the report, including on blocked conversions. The host can display or route it. Keep the original report intact. A valid warning tells you which notice was issued. It cannot approve the mapping or the converted artifact.
