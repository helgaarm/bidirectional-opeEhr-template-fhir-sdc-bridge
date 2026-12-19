# ADR 0004 — Pin standards and assess reuse before production implementation

Status: **Proposed — owner approval required**

Proposal: initial production investigation targets FHIR R4 4.0.1 and a specifically documented Web Template version. Use published SDC 4.0.0 where needed, explicitly recording its package dependencies and their maturity; test SDC 3.0.0 compatibility separately if selected. Do not advertise SDC conformance for an unprofiled base R4 Questionnaire. R4B and R5 require separate adapters/tests.

openEHR RM, AM, ADL, ITS-XML and ITS-REST have separate release/maturity states. Pin them independently; an RM version is not a Web Template version. OPT2 and ADL2 maturity must not be conflated. Source format/export vendor and version belong in provenance.

The Web Template entry point must be paired with its exact OPT and authoring sources before clinical equivalence claims. Test the underlying effective constraints independently; the PoC's Web Template-only preview does not meet this gate.

Before implementing a production converter, evaluate Cistec, other direct converters, openEHR/FHIR joint datatype work, and applicable SDC/openEHR initiatives for integration or reuse. A repository's presence is not evidence of licence compatibility, bidirectionality or independent validation.

Current reuse evidence supports Cistec as a comparator because the tested unit-specific constraints were combined into one numeric range. Evaluate FHIRconnect for data mappings and the R5 joint datatype implementation for value-level differential tests; do not treat either as a demonstrated R4 form inverse. Document commercial OPT-to-form and response-to-instance alternatives as integration options without assuming redistribution rights or reverse authoring.

Keep the project's existing MIT licence. Preserve third-party notices, separate software/model/terminology rights and do not vendor unclear artefacts. A reproducible out-of-tree fetch with immutable hash is preferable to redistributing an uncleared model during discovery.
