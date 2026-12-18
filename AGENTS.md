# Development instructions

The owner approved continuing after Milestone 1. Current scope is Milestone 2: guarded Web Template normalization into the canonical model, explicit FHIR R4 Questionnaire export, reports, CLI and independent validation. Continue using Astra ultra. Do not proceed beyond this milestone, merge, publish packages or create releases without explicit approval.

The owner has delegated revisions and routine project decisions to Bjartur. Decisions relayed from Bjartur in this conversation may be treated as authorized within the approved scope. Do not infer an external account or send messages on the owner's behalf. Decisions materially affecting clinical meaning, security, licensing or the agreed architecture remain with the owner; routine implementation choices can be resolved autonomously and documented.

- Preserve clinical meaning; never infer clinical concepts solely from labels or invent terminology mappings.
- Keep deterministic conversion independent of AI. All AI clinical suggestions require review.
- Distinguish structural, semantic, behavioural and presentation equivalence from source reconstruction.
- Document supported formats/versions and losses. A preserved source blob is not a semantic round trip.
- Research official published specifications first. Record URLs, retrieval dates, versions, evidence and uncertainty. Do not treat CI builds as releases.
- Keep research roles independent but architecture decisions centralized in proposed ADRs.
- Use synthetic clinical data only. Do not log patient data or fetch arbitrary input URLs.
- Keep the proof of concept deliberately narrow. A passing internal test is not independent standards validation.
- Include Java, JavaScript/Node.js and .NET integration considerations; React/TypeScript is the frontend preference. Record backend selection against executed comparison evidence under the approved Milestone 1 scope.
- Run documented tests, update PROJECT_STATUS.md, and keep documentation consistent with implemented behaviour.
- Preserve the existing repository MIT licence; assess third-party code, models and terminology separately.
