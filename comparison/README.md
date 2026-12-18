# Milestone 1 common-fixture comparison

The owner authorized this comparison before production stack selection. Test Java, Node/TypeScript and .NET against the same pinned OPT 1.4 corpus and an independent constraint oracle. All cases are public test models or synthetic mutations; none contains patient data. Clinical-model downloads and derivatives remain in a private cache outside version control.

The fixture builder owns `fixtures/manifest.json`, input digests and the independent XSD results. Each runner owns its directory and `results/<language>.json`. Root consolidates findings into the technology decision. Candidate-specific adapters must not quietly change test expectations.

## Measurement rules

- Native parsing, wrapper input guards, XSD validation, retained model constraints and Web Template projection are separate observations.
- Record the exact source bytes, library revision, dependency versions and runtime. Parsing success is not a fidelity pass.
- Compare occurrences on the same clinical node; distinguish container cardinality, attribute existence and child occurrences.
- Compare quantity bounds per unit, including inclusivity and decimal precision. A global range is not equivalent to unit-specific ranges.
- If a wrapper rejects DTDs before invoking a parser, report native parsing as `not-run`. Do not credit that rejection to the library.
- Unknown or unsupported behaviour produces a finding, never a guessed success. No library is a clinical authority.
- Elapsed times are single-machine observations with startup/cache effects, not production benchmarks.
- All network acquisition is separate from fixture processing. Pin archives and dependencies and record licence scope.

## Results contract

Each case records `id`, `inputSha256`, `native.status` (`accepted`, `rejected`, `error` or `not-run`), `guard.status`, observed source-model properties, diagnostic categories and limitations. Runtime observations may include projected Web Template properties separately. Retained source-model constraints must not be conflated with what a generator exports.

`manifest.json` defines expected paths and outcomes for these bounded cases. The public model's XSD pass does not establish clinical approval or a semantic round trip. No candidate is credited with untested ADL, OET, template assembly, behavioural execution or arbitrary FHIR conversion.
