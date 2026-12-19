# 0030 · Validate the bridge notice with an explicitly selected FHIR profile

Accepted on 19 December 2026 for local synthetic verification. The profiles remain experimental drafts.

## Problem

The [warning contract](0029-conversion-warning.md) puts the project identity and text inside `OperationOutcome.issue.details`. The R4, R4B and R5 base definitions give this element an example binding. A different local code or version can pass the same base checks. The bridge must continue to emit the same warning bytes and retain the same replay rules.

## Decision

Provide one [differential StructureDefinition](../../profiles/conversion-warning/) per release. Pin the profile independently of the conversion and select it explicitly at validation time. Keep identifiers for this project's technical profiles separate from the existing coding URI and from any publisher-supplied Questionnaire declarations.

Require exactly one issue, one details object and one coding. Use primitive `patternCode`, `patternUri` and `patternString` constraints to match the six prescribed values. Every value is mandatory through inherited or tightened cardinality. R5 raised six `eld-24` recommendations on a trial using `fixed[x]`. The primitive patterns satisfy the recommendation and the changed-value controls. Since a pattern permits additional elements, the `bridge-1` FHIRPath invariant counts the children at each level and disallows metadata on the six primitives. A copied warning with added diagnostics must fail. The host still checks receipt placement, JSON syntax, exact content and replay integrity.

## Evidence and alternatives

The [reproducible experiment](../../profiles/conversion-warning/README.md#results-and-limits) compares bare FHIR, complete temporary dictionaries and explicit profiles. In validator 7.0.10 the lookup in `BaseWorkerContext.fetchResourceWithExceptionByVersion` separates the fragment from the base URI. A complete local dictionary at the full URI failed to resolve for all three releases. In an isolated control, replacing the fragment separator with a slash and supplying a matching dictionary detected the altered code but missed a changed version. Treating the base URI as an alias could also collapse distinct fragment identities. Preserve the original URI. The profile checks the literal system, code and version without relying on dictionary lookup.

Neither a standalone profile nor a matching code proves the origin of the warning. Leave terminology warnings visible. Keep the native artifacts, notice, conversion status and clinical decisions unchanged. Any change in the wire contract requires separate compatibility review, versioning and a replay plan.

## Sources

The [source index](../research/evidence/fhir-sources.csv) records the release and retrieval dates. See the published profiling rules for [R4 4.0.1](https://hl7.org/fhir/R4/profiling.html), [R4B 4.3.0](https://hl7.org/fhir/R4B/profiling.html) and [R5 5.0.0](https://hl7.org/fhir/R5/profiling.html), the R5 [ElementDefinition constraints](https://hl7.org/fhir/R5/elementdefinition.html#invs) and [CodeSystem constraints](https://hl7.org/fhir/R5/codesystem.html#invs). The experiment used the [locked validator](../../scripts/hl7-validator.lock.json) with [locked release packages](../../formats/validation/packages.lock.json). Its exact message identifiers and lookup behavior can change between versions.
