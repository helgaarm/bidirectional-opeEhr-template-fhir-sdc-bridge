# 0032 · Verify the warning through isolated FHIR terminology operations

Accepted for synthetic verification on 19 December 2026. No change to conversion, production access or the published preview.

## Decision

Keep [ADR 0029](0029-conversion-warning.md), [ADR 0030](0030-warning-profiles.md) and [ADR 0031](0031-warning-membership.md) in force. Test dictionary resolution independently of the profile and of the HL7 CLI's resource resolver. Use the same experimental, complete, case-sensitive one-concept CodeSystem as the earlier offline dictionary test. Its definition is the original English warning. Only the original URI is loaded. Pair it with the unchanged expansion. No published dictionary, alternate system or new display is asserted.

Run [FHIRsmith 1.2.1](https://github.com/HealthIntersections/FHIRsmith/tree/v1.2.1) with locked R4 and R5 cores in two disposable instances. Follow the upstream [offline deployment guide](https://github.com/HealthIntersections/FHIRsmith/blob/v1.2.1/AIRGAPPED.md) and [terminology module documentation](https://github.com/HealthIntersections/FHIRsmith/blob/v1.2.1/tx/README.md). The [replay instructions and results](../../profiles/conversion-warning/terminology.md) distinguish preloaded content, inline provision, invalid codes and unresolvable dictionaries. The server is an independent implementation. Its project vocabulary comes from the bridge. This can verify server behavior and fidelity to the supplied definition. It cannot establish clinical or regulatory authority.

The test requires the exact stored expansion bytes and checks the complete receipt independently. A terminology server can select a default coding version or accept a different requested ValueSet version. The lookup display observed here is the mnemonic. The definition contains the wording. Neither field is copied into a report.

## Standards and limits

Sources were reviewed on 19 December 2026. Use the published operation definitions for [R4 CodeSystem validation](https://hl7.org/fhir/R4/codesystem-operation-validate-code.html), [R4 lookup](https://hl7.org/fhir/R4/codesystem-operation-lookup.html), [R4 membership](https://hl7.org/fhir/R4/valueset-operation-validate-code.html), [R5 CodeSystem validation](https://hl7.org/fhir/R5/codesystem-operation-validate-code.html), [R5 lookup](https://hl7.org/fhir/R5/codesystem-operation-lookup.html) and [R5 membership](https://hl7.org/fhir/R5/valueset-operation-validate-code.html). Returned echoes and issue details are pinned observations for this implementation. Do not assume all FHIR servers return them.

- [HL7 Terminology Ecosystem IG 1.12.0](https://hl7.org/fhir/uv/tx-ecosystem/en/requirements.html#valueset-functionality) leaves expansion-only ValueSet handling unspecified. The IG's `tx-resource` feature needs explicit support. Advertising operations alone does not guarantee the required content.
- [R5 CodeSystem.url](https://hl7.org/fhir/R5/codesystem-definitions.html#CodeSystem.url) warns about `#` in canonical URLs. Retain the recorded `cnl-1` and the original system, including the fragment.
- [FHIRsmith package selection](https://github.com/HealthIntersections/FHIRsmith/blob/v1.2.1/tx/library.js#L1699-L1710) uses R4 core for 4.x. Do not infer a native R4B terminology result from a route label. Keep the R4B profile tests and unresolved example binding evidence.
- The locked HL7 Validator 7.0.10 was tried with `-tx http://127.0.0.1:3000/tx/r4` and the matching R5 endpoint inside the isolated network. Both stopped at the non-HTTPS metadata URL before code validation. The [HTTP policy](https://github.com/hapifhir/org.hl7.fhir.core/blob/7.0.10/org.hl7.fhir.utilities/src/main/java/org/hl7/fhir/utilities/http/ManagedWebAccessUtils.java) also restricts loopback. Keep these protections. Run the offline CLI with `-tx n/a -no-http-access` separately. No integrated CLI success is claimed.

## Secondary comparison

For an independent R4 check, [Blaze 1.14.0](https://github.com/samply/blaze/releases/tag/v1.14.0) ran with [terminology enabled](https://blaze-server.org/terminology-service.html), `STORAGE=in-memory`, `ENABLE_TERMINOLOGY_SERVICE=true` and Docker networking disabled. Linux amd64 image `samply/blaze@sha256:a63809007496d26664e875e20baa1cc2f438b1370feb66542e732babc92c747a`. This was a separate experiment outside the automated FHIRsmith replay.

To repeat, use the same original dictionary and expansion from the [driver](../../validation/notice/validate_terminology.py) inside that isolated network. POST the exact CodeSystem validation to `/fhir/CodeSystem/$validate-code` before loading. Expect `not-found`. PUT the dictionary to `/fhir/CodeSystem/project` and the expansion to `/fhir/ValueSet/bridge-conversion-notices`. Repeat the driver's exact, other-code, wrong-version, missing-fragment and missing-version requests with `/fhir` as the base.

Blaze accepted the exact code and returned the identical definition through lookup. It rejected `OTHER`, could not resolve version `1.0.1` or the stripped system and accepted an omitted version. Membership against the original expansion returned an `OperationOutcome` with code `exception`, including for the positive case. For diagnosis only, a fresh `https://example.org/ValueSet/test-notice-include` at version `1.0.0` used a single `compose.include` with the same system, version and concept. It returned true for the exact coding and false for `OTHER` and `1.0.1`. That experiment does not validate the stored expansion or replace it.

## Dependency and privacy boundaries

FHIRsmith ([BSD-3-Clause](https://github.com/HealthIntersections/FHIRsmith/blob/v1.2.1/LICENSE), image revision `eb0e97f0cf188e32dfabd10d16327a2f1366dac6`) is a pinned verification tool. Blaze (Apache-2.0, image revision `24a6810824fbfd88379aa83b8a4240afdbde93f0`) was used only for comparison. Neither image is included in a bridge distribution. No dependency redistribution clearance is implied. Upstream image contents require separate review before deployment.

The original local decision covered public documentation and metadata for [external options](../../profiles/conversion-warning/terminology.md#can-i-use-an-external-service). A public service could cache requests or record inputs. The local runner accepts no arbitrary endpoint.

### Subsequent owner-approved public trial

On 19 December 2026 a [separate test](../../profiles/conversion-warning/terminology.md#public-trial) supplied only the reviewed bridge vocabulary to HL7’s public R4 and R5 service. The [offline helper](../../validation/notice/public_terminology.py) prepares exact request bytes and checks saved results. It makes no network requests. The local runner, clinical conversion, privacy defaults and publication status remain unchanged.
