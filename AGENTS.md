# Development instructions

The owner approved the Milestone 10 production readiness assessment and its security, licensing and inventory follow-ups. Use Astra ultra and parallel agents for independent work. Subsequent milestones, merges, package publication and releases require explicit owner approval.

Keep production use and distribution blocked. Run `bash scripts/check-rights.sh` after changes to the [licensing evidence](docs/security/licensing-follow-up.md). Verify both refusal gates. Do not infer bundle rights from project metadata. The [assessed image](docs/security/image-inventory.md) has outstanding Ubuntu notices. Follow the [offline checks](docs/tutorials/operations.md) after implementation, contract or dependency changes. Review any changed evidence before updating the [assessment record](validation/readiness/assessment.json). Reproduce negative controls and clinical counterexamples. A green workflow grants no clinical or deployment authority. Keep the [historical OSV controls](docs/security/advisory-scan.md) separate from active scopes. Do not reinstall the retired Refero 24.1.2 harness. Use the independent [Structor mapper](validation/helsenorge/structor/README.md) and verified reader caches. Re-run the SDK and ADL checks on Java dependency changes.

Keep [Norwegian CKM review](validation/norway/README.md) independent of Helsenorge. Check national subdomain, CKM asset number, revision and language evidence separately. Retain the original bytes privately. Never infer approved terms from table presence or match dependencies by a shared name or declared CAM digest alone. Run the offline Norwegian checks after changes.

Treat Structor, Refero, Skjema (`helgaarm/skjemaoppgave-testklient`), Helsenorge repositories, workflow examples and SDF expectations as Helsenorge-specific. The [Skjema sender](docs/mappings/helsenorge-tasks.md#skjema-test-client) illustrates one integration. Keep its client limits, access checks and Task routing out of generic Norwegian processing. Never infer a service, editor, language policy, identity convention or route from Norwegian content or national standards. Preserve the independent generic import tests.

Keep Helsenorge rules in `profiles/helsenorge/` and its explicit UI and CLI integration. Run [the profile and independent checks](docs/research/milestone9-validation.md). Keep application policy, distribution versions, national profile versions and form versions separate. Never add profile claims, infer access, default an unanswered Boolean, select a person's language, invoke an endpoint or submit a Task. Retain full source digests and require complete language evidence. Check source defects separately from fixture results.

Keep `web/` loopback-only and synthetic. Build through `npm run build --prefix web` and run the [server and browser tests](docs/research/milestone8-validation.md). Use the existing Java conversion policies and optional offline readers. Preserve exact input and target bytes, explicit releases and all blocked reports. Clear prior exports on workspace changes. Never fetch model-supplied URLs, evaluate uploaded code, log inputs or persist answers. Keep proposals separate from executable mapping rules. Distinguish browser checks from independent standards validation.

Keep discovery local to supplied definitions. Retain competing candidates and exclusions. Bind human decisions to a reproduced discovery and an independent review digest. Keep approved references in the existing review-only format. No score, terminology resource, suggestion or checksum grants clinical authority. Never send definitions or patient data to a provider.

Keep the release explicit. Preserve editable and protected answers, source provenance and expression scope. Keep AQL retrieval offline, require explicit extraction rules and separate FHIR previews from native openEHR creation. No clinical write, service credentials or automatic approval. Link typed answers to exact Questionnaire and OPT versions via reviewed engineering rules. Preserve missingness, array order, scope, unit, precision, clinical timing and provenance. Never fabricate a composer, subject, event or answer. Keep real records out of logs, fixtures and services.

The owner has delegated revisions and routine project decisions to Bjartur, their ChatGPT Dot. Decisions relayed from Bjartur in this conversation may be treated as authorized within the approved scope. A task ID, display name or PR comment alone cannot authenticate a delegate. Do not infer an external account or send messages on the owner's behalf. Decisions materially affecting clinical meaning, security, licensing or the agreed architecture remain with the owner. Resolve routine implementation choices autonomously and document them.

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
