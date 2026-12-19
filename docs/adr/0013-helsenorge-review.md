# ADR 0013 — Separate local Helsenorge review from delivery

**Implemented for synthetic review, 2026-12-18.** Production decisions remain open.

## Evidence

The [public NHN documentation](../research/helsenorge.md), [three pinned packages](../research/helsenorge-packages.md), [HL7 validation](../research/helsenorge-validation.md) and [Refero behaviour](../research/helsenorge-refero.md) answer different questions. Helsenorge SDF uses R4. Neither an SDC release nor the Norwegian base package identifies an authoritative, executable Helsenorge forms contract. Independent tests exposed disagreements in identifiers, source definitions, item controls and treatment of unanswered questions.

## Decision

The service boundary is explicit. Norwegian modelling guidance and national terminology may apply in many settings. Structor, Refero, the [Skjema sender](../mappings/helsenorge-tasks.md#skjema-test-client), Helsenorge repositories, SDF rules and Task contracts apply only to the selected Helsenorge use case. Never select that service using language, territory, an OID, a catalogue identifier or the presence of a Norwegian profile. [Generic import regression tests](../../validation/helsenorge/test_profile.py) exercise Bokmål and Nynorsk with the profile absent from the classpath.

The optional [Java module](../../profiles/helsenorge/src/) consumes the generic engine and its exact bytes. The core builds without it. A pinned [review policy](../../profiles/helsenorge/policy.json) binds public revisions and a [package lock](../../profiles/helsenorge/packages.lock.json). Load the policy and verify its hash and the lock hash on each call. Verify third-party archive and member bytes separately during testing. The runtime never downloads them. Version the local policy independently of an npm release, form business version and FHIR release.

```mermaid
flowchart LR
  WT[Web Template] --> M2[Generic projection]
  ADL[ADL2 with translations] --> M4[Generic reader and projection]
  M2 --> Q[R4 definition]
  M4 --> Q
  Author[Independent author] --> Q
  Q --> L{Source and labels agree?}
  Manifest[Explicit identities and translated labels] --> L
  L -->|yes| F[Local SDF checks]
  L -->|no| B[Blocked report]
  Q -->|inspect| F
  F -->|issue| B
  F -->|extended draft| R[Replay exact bytes]
  R --> D[Draft for review]
  F -->|pair| P[Check typed response]
  QR[Local synthetic QR] --> P
  Q --> Compare[Compare original and re-export]
  Structor[Optional Structor export] --> Compare
  Compare --> Report
  Task[Task or request Bundle] --> T[Inspect identifiers only]
  D -. synthetic fixtures .-> V[HL7 validator and Refero tests]
  P --> Report[Findings]
  T --> Report
  V --> Evidence[Independent evidence]
```

One local operation returns one language variant. Require a complete, hash-bound label table and operator-supplied identities. Preserve item links, clinical codes, constraints and typed conditions. When complete embedded translations agree, keep their exact JSON values and pointers in the manifest. Flag their removal from the single-language output. Retain the original request for byte replay. A new canonical cannot inherit upstream approval, security context or a claim of conformance. Reject unsupported access or behavioural metadata. Withhold targets in strict mode.

Policy 1.1.0 adds an [authoring comparison](../mappings/helsenorge-authoring.md). Match each intended locale explicitly and preserve separate identities. A searchset represents editor output. Task collections and response collections have distinct contracts. The response review flags uncertain Boolean intent even for a correctly typed answer.

Inspect a Task independently. Never infer preferred language, authority or subject from its focus. An explicit R4 QR must match the versioned link and the bounded answer contract. A warning identifies an omitted language on an in-progress draft. Never manufacture that language or treat an absent answer as a negative answer.

## Alternatives and consequences

- Installing a national package globally would let Norwegian assumptions change unrelated conversions. Compile the profile only for its CLI, tests and the loopback host.
- Assigning `meta.profile` from the npm version would imply a business version absent from the drafts. Silently repairing slicing rules could change allowable data. Keep the known defects in independent evidence.
- Bundling Refero in the product would introduce additional rendering, dependency and expression behaviour. Exercise it offline on fixed examples only. The workbench uses its own restricted preview.
- The profile supports an explicitly limited subset. A blocked result can be valid in another system. Neither a checksum nor an unblocked draft proves translation quality, clinical equivalence or permission to transmit. Obtain current NHN acceptance criteria, access rules, bilingual clinical review and content rights before considering delivery.

See the [mapping policy](../mappings/helsenorge.md), [walkthrough](../tutorials/milestone9-helsenorge.md) and [test record](../research/milestone9-validation.md).
