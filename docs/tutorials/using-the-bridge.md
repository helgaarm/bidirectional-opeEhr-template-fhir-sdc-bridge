# Using the openEHR–FHIR SDC Bridge

![Choose a template or Questionnaire, map its fields via a neutral model, review meaning, units and losses, then save the draft and report. If blocked, resolve the reasons in the report.](images/using-the-bridge.png)

Start with a **model** to design a form or template. Use the separate **data** workflow when you already have answers and a reviewed mapping to a specific target. Try the synthetic examples locally. Keep real records out of this research preview.

## Try both directions

[Build and start the workbench](../../web/server/README.md#build-and-start). Open the loopback address printed by the server. The built-in examples need no account or connection to a health record.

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

The general workbench uses the [0.1.0 canonical model](../specifications/canonical-model-v1.md). The [0.3.0 clinical model](../specifications/clinical-model.md) has a separate, narrower review path for context, time, absence and measurements. Try **Family history → Load reviewed example → Review answers → Download review**. Check who answered and which relative each answer describes. A negative answer, a withheld answer and absent details have different meanings. [Inspect that example](../mappings/family-interview.md).

## Try a completed response

A form definition has no patient answers. **Form preview** produces an in-progress draft. The unlinked Vital signs draft cannot be sent through the measurements mapping. Use the separate completed [Measurement notes response](../../examples/data/measurements/response.json) and its [execution context](../../examples/data/measurements/context.json).

Follow the [command-line walkthrough](milestone5-data.md#inspect-a-round-trip) after [preparing the local tools](milestone5-data.md#prepare-the-local-tools). It verifies the receipt, exports a Composition and converts it back to a response. Look for `171.20` cm, a step count of zero on the first reading and a missing count on the second. The example compares the returned XML with the expected file. No records are stored in a clinical system.

## If you integrate the bridge

Read the status, losses and validation findings separately. The [review warning](../specifications/conversion-warning.md) is a FHIR `OperationOutcome` in the report, including on blocked conversions. The host can display or route it. Keep the original report intact. A valid warning tells you which notice was issued. It cannot approve the mapping or the converted artifact.
