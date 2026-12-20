# Register and test template–Questionnaire mappings

Mapping sets are part of the existing [local workbench](../../web/server/README.md#build-and-start). They use the same Workspace, Java library, worker, model readers, preview, semantic review and file downloads. Use synthetic data in a private loopback session.

## Open or create a set

Choose **Mapping set** in the workbench. **Measurement notes**, **Medicines** and **Batch** open reproducible packages with the project's existing locked synthetic agreements. **Start empty** creates a draft; **Use current model** keeps the exact currently loaded definition. **Use generated pair** also keeps its available generated counterpart and the generation evidence.

Use **Add model** or **Add from library** to add an independently supplied definition. Choose its actual format and FHIR release. Selecting two existing definitions does not generate a replacement. The editor assigns model aliases, so identical `linkId` values in different Questionnaires remain distinct.

A selected Web Template can produce a draft using **Generate Questionnaire** and the existing conversion policy. For other supported native formats, generate in the existing import/conversion flow and use the generated pair. The draft has no invented publisher canonical, business version or SDC conformance claim. The new form still needs reviewed field bindings and an available instance adapter.

**Only have a report?** inspects the supported synthetic COMPOSITION structure without saving values. It marks the model as unresolved and instance-observed. One instance cannot establish optionality, maximum repeats, defaults or allowed values. Supply a real supported definition before registering an executable route.

## Register directions and fields

Select the templates and Questionnaires, then choose one registration:

| Choice | Registered instance conversion |
|---|---|
| TP → QR · Forward | COMPOSITION conforming to the template → QuestionnaireResponse |
| QR → TP · Reverse | QuestionnaireResponse → COMPOSITION conforming to the template |
| Both · Two separate routes | One explicit route in each direction, with independent bindings and capability checks |

TP denotes the template governing the record; reverse execution produces a COMPOSITION, not a new template. Registering both directions does not invert a transformation or copy review authority. Registration, field coverage, technical capability and return-test evidence have separate displays.

The field editor records qualified source and target endpoints, binding-use proposals, existing rule references, exclusions and reasons. Imported packages can reference existing canonical `Binding` and `MappingRegistry.Rule` objects; this editor does not create a new canonical rule language. **Review connections** opens the existing Semantic review against the selected WT 2.3/R4 pair. Switching to **Report**, **Source & target**, **Form preview** or **Export** preserves the mapping revision and active route. A review-only rule cannot enable record conversion.

**Freeze revision** locks the saved definition and rule bytes. **New revision** creates a new editable version and detaches evidence belonging to the previous revision. Save the old package first to retain that evidence. Changing the route, models or revision invalidates dependent trial outputs; late replies cannot restore them.

## Plan, run and compare

Open **Report**, select a report date and **Check plan**. The core checks exact model/rule locks, direction, binding coverage and the admitted adapter. Missing support gives a blocked report, not an executable plan. Plans are specific to their revision, route, direction, policy and date.

For the three included packages, **Load test inputs** supplies local fixture inputs and explicit context. Alternatively supply the exact native input and context yourself. The current instance adapters require completed R4 responses and the existing agreement's exact scope. A preview response is in progress and is refused by a completed-only adapter; the workbench does not change its status.

Run the trial and inspect the native target, trace, coverage and report. **Round trip** requires an independently checked return plan and explicit return context. It converts the actual first target and compares the returned typed content and occurrence structure. Replaying saved source bytes is not a return test.

Batch rows carry explicit `inputId`, `eventId` and model alias. Every declared source alias must occur once in each event group, with consistent subject and event time. Equal timestamps alone never join records. The batch adapter runs the existing admitted pairs independently and returns all outputs atomically. General clinical splitting and merging remain unavailable.

## Save and resume

**Export** offers the exact mapping package, definitions and separate review artifacts. Reopen the package with **Open a saved package**. The core verifies its documents and revision locks again. Packages contain definitions, route registrations and references; they do not contain trial records, answers or execution context. Keep trial evidence separately when it is needed for review.

A single successful run offers the exact native target. Multiple outputs use a versioned target package with distinct output identities and checked digests. The browser verifies the whole target and each output against the receipt before enabling downloads. A blocked or empty target offers no native export. The fixed conversion warning stays in the report, outside clinical resources.

## Current support

| Capability | Implemented scope |
|---|---|
| Model registration | WT 2.3, explicit R4/R4B/R5 Questionnaire JSON and supported scoped or companion-backed OPT XML v1. Exact local bytes and revision identity; no remote resolution. |
| Unknown-model handling | Inspection and draft registration for supported definitions; value-free observed COMPOSITION structure. Unsupported readers are refused. |
| Missing Questionnaire | Existing WT projection or an available generated pair from the workbench conversion flow. Generation alone supplies no instance mapping. |
| Route editing | Forward, reverse and paired routes, model aliases, qualified bindings, explicit assembly and existing rule references. |
| Native trial and return test | Existing **Measurement notes** and **Medicines** R4/COMPOSITION agreements, including altered synthetic answers within those agreements. |
| Multiple inputs and outputs | Grouped atomic batches of those admitted pairs, explicit event membership, per-output identity and verified export. |
| Other registered mappings | Inspectable and resumable; trial execution is blocked until a specific tested adapter is admitted. General split/merge, arbitrary transformations and terminology conversion are unavailable. |

Registration and technical checks grant no clinical approval. The [support matrix](../specifications/support-matrix.md), [specification](../specifications/workbench-mapping.md) and [operation contract](../mappings/workbench-operations.md) describe the remaining boundaries.
