# Feasibility assessment

Status: Milestone 0 engineering assessment, subject to clinical and owner review. Evidence is linked through [references](references.md), [openEHR](openehr-ecosystem.md), [FHIR/SDC](fhir-sdc-ecosystem.md), [prior art](existing-converters.md), [libraries](library-comparison.md) and the [mapping matrix](../mappings/feature-matrix.md).

## Conclusion

A useful, vendor-neutral bridge is feasible as a deliberately bounded, version-aware mapping platform. Generic automatic semantic equivalence between arbitrary openEHR templates and independently authored FHIR SDC Questionnaires is not justified by the standards or this experiment. Syntax, form structure, clinical interpretation, executable behaviour and complete clinical instances require different evidence.

The most defensible first implementation is one documented Web Template dialect to a constrained R4 Questionnaire subset, with explicit losses and a versioned external mapping manifest. Reverse conversion should initially reuse reviewed archetypes or emit clearly identified draft proposals. It must not promise a valid reusable clinical model from labels alone.

Web Template is the first executable interface, not the complete evidence source. Before making clinical equivalence claims, obtain the matching OPT and authoring sources and compare effective constraints independently. A Web Template alone cannot establish what its producer omitted.

## Scenario assessment

| Requested scenario | Feasibility and automation boundary | Milestone 0 implementation |
|---|---|---|
| Template → Questionnaire | Automatic for tested structural/type subset; advanced constraints, clinical context and behaviour need extensions, manifests or rejection | Narrow Web Template preview experiment only |
| Archetype → Questionnaire/module | Feasible for supported flattened constraints; reusable module boundaries require decisions on context, slots and assembly | Research only |
| Independently authored Questionnaire → template | Requires explicit clinical mapping, context and validated archetype assembly; form hierarchy alone is insufficient | Research only |
| Questionnaire → candidate archetype | Draft syntactic generation possible with AOM/ADL tooling; clinical entry type, identifiers, terminology and specializations require review | Research only |
| Existing archetype reuse | Feasible with curated registry and clinical review; lexical similarity is candidate evidence, not equivalence | Research only |
| Generic questionnaire storage in openEHR | Possible where a suitable reviewed model is chosen; storing questions/answers is distinct from reusable domain clinical modelling | Research only; no selected authoritative generic archetype |
| Model semantic round trips | Feasible for a declared intersection with proven rules; source reconstruction is a different result | Not demonstrated |
| Composition ↔ QuestionnaireResponse | Feasible with a matching model/mapping lock, repeated-instance semantics and independently validated execution context | Source-path value projection only, not Composition generation |
| Composition ↔ FHIR clinical resources | Requires resource/profile-specific mapping; refer to joint datatype work and existing bridge implementations | Not implemented |
| openEHR prepopulation | Feasible through AQL/REST or FHIR façade adapters, with explicit source/context/provenance and stale/conflict policies | Not implemented |
| Unrestricted expression conversion | Not supportable by textual substitution; a small typed AST subset may be feasible with behavioural tests | Not implemented |
| Exact source reconstruction | Feasible if source, digest and transformation metadata are retained; not proof of semantic conversion | Not claimed as semantic success |

## Why independent reverse conversion is difficult

A form containing a decimal labelled “temperature” does not establish body vs device temperature, measurement site, method, unit, timing, subject, clinical entry type or intended archetype. Even a terminology binding does not automatically supply an entire template's context. Repetition may represent repeat visits, multiple answers or multiple observations; these have different openEHR event and containment semantics.

Three strategies must therefore remain explicit:

1. **Reuse approved clinical archetypes.** Find candidates using terminology, descriptions, types and structural context; require accountable review for clinically consequential choices. Assemble and independently validate the resulting template.
2. **Store a questionnaire as questionnaire content.** Evaluate a suitable generic model with clinical governance. This can preserve content without claiming domain-specific semantic integration.
3. **Generate candidate archetypes.** Use genuine ADL/AOM tooling, mark drafts, preserve provenance, validate syntax/constraints and require clinical review. Do not automatically publish them as authoritative clinical models.

## Information preservation

Use structured source constructs and mapping manifests, not only opaque blobs. Store original identifiers, paths, terminology namespaces, constraints, expression language/context, source versions and mapping decisions. Distinguish target-enforced constraints from preserved but unenforced constraints. A target requiring bridge-specific support must declare that support.

The proposed linked intermediate model separates clinical constraints from form behaviour. JSON mapping records can express cross-model rules while ConceptMap remains appropriate for curated terminology relationships and StructureMap for supported FHIR transformations. Neither is presumed to describe arbitrary openEHR semantics without an explicit metamodel/runtime agreement.

## Reuse and technology implications

The Java ecosystem provides the strongest combined candidate coverage for openEHR and FHIR parsing/validation in this discovery. The EHRbase SDK's dependency-managed Archie version must be respected; independently selecting latest versions is not a tested stack. Firely provides a strong .NET FHIR option, while openEHR authoring/parsing coverage needs a separate integration spike. Node.js is appropriate for a small local experiment and TypeScript form work but this does not establish full ADL/OPT support.

Existing direct converters and the openEHR/FHIR joint work must be assessed before building production equivalents. The proof of concept is an independently written experiment to measure gaps, not a decision to replace reusable projects. No third-party converter source code is copied solely because it is publicly visible.

The Cistec comparison on the same public model merged separate Celsius and Fahrenheit bounds into one 0–200 range, supporting its use as a comparator rather than a fidelity-preserving core today. FHIRconnect is relevant to clinical data mappings, while the joint datatype reference implementation targets R5. Neither establishes an inverse from an independently authored R4 form to an openEHR template. See the prior-art report for pinned revisions and reproduction evidence.

## Risks and gates

| Risk | Required response |
|---|---|
| Flat presentation loses clinical semantics | Separate clinical/form models; explicit unsupported constructs and loss accounting |
| Unequal cardinality and constraint expressiveness | Preserve min/max/existence/occurrences independently; strict refusal or tested extension/runtime enforcement |
| Model and terminology licences differ from source-code licence | Separate intake review, attribution and permitted redistribution checks |
| SDC package dependency maturity | Lock actual published packages and transitive dependencies; disclose ballot/development components |
| Version skew across libraries | Resolve one tested dependency graph; do not infer compatibility from individually available releases |
| Independent validation incomplete | Report exact checks performed and blocked checks; no full conformance claims |
| Helsenorge renderer/API mismatch | Isolated versioned adapter, authoritative public evidence and later integration tests |
| Clinical review availability | Owner appoints accountable reviewers before approving semantic mappings |

## Research limits

This is a reproducible initial discovery, not an exhaustive systematic literature review or certification. Public documentation, package metadata and source inspection do not prove runtime compatibility, current vendor support or legal permission to redistribute every clinical artefact. Private APIs, inaccessible papers and unverified product claims remain gaps. Exact source records and search limitations are in each research report.

At the milestone boundary, approve or amend the [owner decisions](../architecture/owner-decisions.md). Further implementation is not authorized by a feasibility conclusion alone.
