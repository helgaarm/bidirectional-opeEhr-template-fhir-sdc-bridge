# Register and test template–Questionnaire mappings

Open the [local workbench](../../web/server/README.md#build-and-start) and use synthetic files only. A **mapping set** keeps the model definitions, their exact revisions and the links between fields. A **route** describes one direction of data transfer. You can save a route for review even when there is no implementation that can run it.

For a guided example with screenshots, follow the [Norwegian demo](workbench-demo.md). For a single model conversion, see [Explore a conversion](milestone8-workbench.md).

## Open or create a set

Choose **Mapping set** in Workbench. If a set is already open, **Save current set** downloads its registration before you switch.

| What you have | How to start |
|---|---|
| No files | Choose **Measurement notes** for a [first trial](#plan-run-and-compare), **Medicines** for repeated medicines and a Boolean answer, or **Batch** for both. |
| A saved set | Choose **Open a saved package** and select `mapping-package.json`. The worker checks the documents and revision again. |
| A model open in Workbench | Choose **Use current model** to retain its original definition. When available, **Use generated pair** adds the generated counterpart too. |
| Existing definitions | Choose **Start empty**. Use **Add model** to select a file, confirm **Source FHIR release** for a Questionnaire and choose **Add to mapping**. Alternatively, select a **Library model** and choose **Add from library**. |
| A template, no Questionnaire | Add a supported Web Template 2.3, select just that template, choose **Generation policy** and click **Generate Questionnaire**. Inspect the local R4 draft and its generation report. |
| A report, no template | In a draft, expand **Only have a report?** and choose **Inspect report**. Try the [synthetic COMPOSITION](../../examples/data/measurements/composition.json). |

An observed report shows paths and types for the supported EVALUATION structure. The `instance-observed` view is temporary and leaves answers out. One example cannot establish required fields, repetition limits, defaults or allowed answers. Supply the actual definition to register a route. A new Questionnaire needs an explicit publisher identity and review before reuse as a versioned target. The generator makes no SDC conformance claim.

## Register directions and fields

In **Models and registration**, select at least one template and one Questionnaire. Each model has an alias such as `tp` or `q`. This distinguishes items with the same `linkId` across forms. Existing definitions retain their original bytes.
Pick an option under **Registration** and click **Register routes**.

| Choice | Input | Output on a supported route |
|---|---|---|
| **TP → QR · Forward** | COMPOSITION conforming to the template | QuestionnaireResponse |
| **QR → TP · Reverse** | QuestionnaireResponse | New COMPOSITION conforming to the template |
| **Both · Two separate routes** | One input per direction | Each route has its own bindings, context and checks |

Choose **Active route**. Select one or more fields on each side, describe your reasoning in **Binding rationale** and choose **Save binding**. To document an omission, choose **Exclude source fields** under **Disposition** and give a reason. Use **Inspect binding** to reopen a selection.

For a Web Template 2.3 and R4 4.0.1 Questionnaire, choose **Review connections**. Semantic review offers the current pair and requires a matching [local catalogue](../mappings/workbench-review.md). Return to **Workbench → Report** to inspect coverage without reimporting the set.

The editor records proposals and exclusions. Imported mappings can reference existing canonical `Binding` and `MappingRegistry.Rule` objects. Saving a revised binding removes the execution implementation from that route. A second direction, a review decision or a frozen revision alone cannot authorize a conversion.

### Make a forward-only revision

Start with **Mapping set → Measurement notes**. Export the original package. Choose **New revision**, select **QR → TP** under **Active route**, then choose **Remove route → Freeze revision**. The remaining **TP → QR** route can still run. The workbench refuses a return conversion without a registered reverse route, even though the underlying test agreement supports both directions.

Export the new revision separately. The original retains its evidence. Changing the active route, model or revision clears the dependent trial and downloads. A failed import leaves the open set intact.

## Plan, run and compare

1. Open **Mapping set → Measurement notes** and select **TP → QR**. Under **Report**, confirm **Report date** and choose **Check plan**. Expand **Plan and verification evidence** to inspect the checks. The plan is tied to the revision, route, direction, policy and date. The report date supplies no clinical timestamps.
2. After **Plan ready**, choose **Load test inputs → Run trial**. Alternatively, provide the [COMPOSITION](../../examples/data/measurements/composition.json) under **Synthetic input** and the [context](../../examples/data/measurements/context.json) under **Execution context**.
3. In **Source & target**, choose **Trial output · response**. The first reading has `171.20` cm, zero steps and two remarks. The second has `172.5` cm and one remark. Its step count is absent. Check the [expected response](../../examples/data/measurements/returned.json).
4. Save the output and receipt before another trial. Choose **Round trip → Run instance round trip**. The first conversion produces a real target for the second leg. The built-in test supplies the same explicit context for each leg. With your own files, supply **Return context** separately. The final output is in the starting format.
5. Switch **Active route** to **QR → TP**. Check the plan again, then load the test inputs and run the trial. This time a [completed response](../../examples/data/measurements/response.json) yields **Trial output · composition**. Inspect the separately supplied composer and event start. Repeat the round trip from this direction to test both starting points.

**Round trip passed** covers the declared fields, values, order, decimal scale and context for this test. A failed return preserves the first leg's receipt and withholds the final target. Read the warning and any losses. Clinical approval and independent standards validation are separate.

### Try a batch

Open **Mapping set → Batch**. Choose **TP → QR**, then **Report → Check plan → Load test inputs → Run trial**. The first event produces one response for each Questionnaire. In **Source & target**, select **Trial output package** or either individual output. The medicines response preserves `false` for `follow-up`.

Use **Add event** to supply another complete group of inputs. Each event needs one record and context per declared source alias, with consistent subject and event time. The event ID groups the rows. Equal timestamps alone never join records. Each output keeps a distinct `outputId`, even if two results have identical bytes. A failure in any required row withholds all outputs for that run.

## Save and resume

| **Export** choice | Contents and use |
|---|---|
| **Mapping package** | `mapping-package.json` restores model definitions, route registrations, saved proposals and references. |
| **Inspection report** | `mapping-inspection.json` records model identities and route assessments. |
| **Trial receipt** | `mapping-receipt.json` records each leg, context and input digests, output identities, warnings and checks. |
| **Trial output · response** or **Trial output · composition** | `trial-output.json` contains the exact single native result. |
| **Trial output package** | `mapping-targets.json` contains multiple verified results. **Export** also offers individual files after the whole package and its receipt pass verification. |

Use **Mapping set → Open a saved package** with `mapping-package.json`. Inputs, answers, trial outputs and execution context stay outside this package. Keep those files privately if you need to reproduce a run. Recheck the plan after reopening. A blocked trial offers a receipt and no target download.

## Current support

| Capability | Implemented scope |
|---|---|
| Definitions | Web Template 2.3, R4/R4B/R5 Questionnaire JSON and the supported scoped or companion-backed OPT XML v1 subset. Model references never trigger network access. |
| Native trials | The [Measurement notes and Medicines agreements](../mappings/clinical-data.md) accept synthetic COMPOSITION JSON and completed R4 4.0.1 responses within their exact constraints. Batch runs these pairs independently. |
| Other mappings | Registration, review and export. General clinical split and merge operations, arbitrary transformations and terminology conversions remain unavailable. |
| File limits | 256 KiB per JSON definition or record, 4 KiB per execution context and 6 MiB per encoded request or reply including escaping. |

## Troubleshooting

| Symptom | Action |
|---|---|
| **Plan blocked** | Inspect the blockers. `DRAFT_REGISTRATION` requires a frozen revision. `MAPPING_IMPLEMENTATION_UNAVAILABLE` means the registered relationship lacks a supported implementation. Use a built-in agreement for a runnable example. |
| **Run trial** is disabled | Confirm the date and active route, choose **Check plan**, then load a record and explicit context for every row. A return test needs a paired route and **Return context**. |
| **Trial blocked** | Inspect the receipt. For `CONTEXT_REQUIRED`, supply the named fields. For `QR_CONTEXT`, check the response status and context. **Form preview** creates an in-progress draft. Use the completed test response. |
| `MODEL_REVISION_MISMATCH` or `STALE_MAPPING_PLAN` | Reopen the original package and check the plan again. Create a new revision to change the definitions or bindings. |
| An earlier download disappeared | A new trial or route change invalidates previous outputs. Reproduce the original run with its exact inputs and context. |

See the [support matrix](../specifications/support-matrix.md), [specification](../specifications/workbench-mapping.md) and [operation contract](../mappings/workbench-operations.md#integrated-mapping-requests).
