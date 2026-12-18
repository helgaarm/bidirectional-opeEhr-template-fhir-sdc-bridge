# Development instructions

The owner approved Milestone 1, starting with the Java, JavaScript/TypeScript and .NET same-fixture comparison, and requested continued Astra ultra use. Complete the comparison before selecting the implementation stack and freezing canonical contracts. Milestone 1 includes canonical model, mapping metadata, validation, classification and representative fixtures. Do not proceed to Milestone 2, merge, publish packages or create releases without explicit approval.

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
