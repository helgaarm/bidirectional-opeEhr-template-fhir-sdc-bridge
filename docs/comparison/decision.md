# Executed technology comparison and decision

Milestone 1, 2026-12-18. The owner approved the same-fixture comparison and continuation into the canonical model. The selected backend direction is **Java**, with an isolated canonical contract library and separately bounded standards adapters. React/TypeScript remains the workbench direction, and JavaScript/TypeScript and .NET remain supported contract/integration targets.

This is a decision for the next implementation increment, not production certification. The corpus tests **ADL 1.4-era OPT XML namespace v1**, not the namespace v2 AM 1.4 schema, ADL2, OET, arbitrary templates or clinical correctness.

## Comparable executed observations

The [fixture guide](fixtures.md) specifies 12 cases, immutable sources, independently evaluated XSD outcomes and 29 selected node/constraint probes over seven valid inputs. The [summary](../../comparison/summary.json) is recomputable with `python3 scripts/comparison-summary.py`; it checks input and manifest hashes before comparing observations.

| Observation | Java SDK 2.37.0 / XMLBeans | Ehrtslib 0.24.0 / Node | DotnetOpenEhr 2026.623.26-beta.0 |
|---|---|---|---|
| Seven valid cases, 29 selected node probes | All matched | All matched | All matched |
| Four invalid non-DTD cases | Native parse rejected 2; explicit XMLBeans schema check rejected the other 2 | Native parse accepted all 4 | Native parse rejected 3; missing template ID accepted |
| DTD sentinel | Wrapper refused; native not run | Wrapper refused; native not run | Wrapper refused; native not run |
| Finite occurrences vs attribute cardinality/existence | Distinct values retained in typed source model | Distinct values retained in AOM | Distinct values retained in typed source model |
| Unit-specific bounds and precision | Retained in targeted source and projection tests | Retained when reading per-unit lists; a global field is insufficient | Retained in targeted source tests |
| Valid input without description | Typed source valid; Web Template generator throws | Parsed/projected | Parsed |
| Other meaningful gaps | Explicit validation mandatory; dependency version conflict needed resolution | Unknown type and malformed XML accepted; generated paths differ from paired SDK Web Template | Six slot assertion texts were empty in exposed model; embedded terminology licence notices need clarification |

The seven valid cases and their 29 nodes are a small controlled sample. They are not 29 independent clinical models or evidence of comprehensive support. The DTD result belongs to our wrapper, not the libraries. Exact timings and memory observations are in each runner's report and are not comparable production performance benchmarks.

## Why Java now

Java provides the most defensible tested path from a typed source model through a separate schema check to projection, with the invalid cases stopped before projection. Existing openEHR and FHIR libraries also provide concrete reuse opportunities. HAPI's additional smoke check preserved Boolean false and the decimal token `12.30`; that is a serialization observation, not Questionnaire or SDC validation.

The Java generator's failure on a valid missing-description case is retained as a regression and an explicit limitation. Do not invent source metadata to make it work. An adapter must return a diagnostic or use a reviewed source-model path. The comparison's mixed HAPI/Jackson dependency graph required an annotation-version pin; this is why the new canonical core has its **own seven-JAR lock**, rather than inheriting the full 77-JAR experimental standards classpath.

The .NET parser is a serious alternative, but slot-expression fidelity and the terminology package's conflicting embedded-content notices need resolution before adopting it for strict mappings or redistribution. Ehrtslib remains useful for independent comparisons and future UI experiments, but must not become the input-validation boundary based on this run. Its Web Template paths must be treated as a distinct producer/dialect.

## Implementation consequences

1. Java 21 reference canonical library, JSON Schema 2020-12 contracts and explicit graph/mapping invariants. No FHIR or openEHR conversion is added to this library in Milestone 1.
2. Generate Java, TypeScript and C# data-transfer definitions from one schema source. Compile and round-trip the same examples; continue schema validation at the boundary because static types cannot encode all constraints.
3. Keep exact decimal values as lexical strings. Do not round through JavaScript numbers. Keep context, terminology and behaviour unresolved unless supported by separate evidence.
4. Keep mapping selection deterministic, exact and review-aware. A selected rule is not executed here, nor does it confer clinical approval.
5. Require independent source syntax/schema checks before any future standards projection. Add namespace v2, alternate exporters, clinical review and broader domain fixtures in their scheduled milestones.
6. Revisit this decision when candidate fixes, materially different formats or deployment constraints change the evidence. No package, container or clinical release is authorized by this decision.

Detailed runners: [Java](java.md), [TypeScript](typescript.md), [.NET](dotnet.md), [independent review](review.md). The historical [Milestone 0 library survey](../research/library-comparison.md) remains a desk review; this document records the executed increment.
