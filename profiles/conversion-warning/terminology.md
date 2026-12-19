# Verify the warning with a terminology service

The [unchanged warning](../../contracts/conversion-warning.json) carries a project code. A server needs the project dictionary to resolve that code. Two local configurations of **FHIRsmith 1.2.1** verified it on **R4 4.0.1 and R5 5.0.0** on 19 December 2026. One loaded the dictionary and [ValueSet](ValueSet-bridge-conversion-notices.json) at startup. The other received them with individual requests.

## Which check answers my question?

| Question | Check |
|---|---|
| Does this receipt contain the correct severity, issue type, coding and wording? | Use the [host checks](../../examples/notice/) and select the [bound profile](review.md). Include R4B 4.3.0 here. |
| Does the dictionary recognize this exact code? | Call `CodeSystem/$validate-code`. Require a positive boolean and compare the returned system, code and version where provided. Review all diagnostics. |
| What does this code mean in the loaded dictionary? | Call `CodeSystem/$lookup`. Compare `definition` with `issue[0].details.text`. The observed `display` is the code itself. Never write it back into the warning. |
| Is this coding in the review ValueSet? | Call `ValueSet/$validate-code` with the full Coding. Check the ValueSet identity and version independently. |
| Did conversion preserve clinical meaning? | Review the source, output, mapping and loss report. None of these terminology checks answers that question. |

Keep the whole system string including `#conversion-notices`. A URI in JSON is a value. Do not dereference it, split off its fragment or use the repository URL as an alias. The [driver](../../validation/notice/validate_terminology.py) uses JSON POST bodies throughout. Conversion itself still makes no terminology request.

## Measured results

The [machine record](../../validation/notice/terminology-evidence.json) covers 19 installed-vocabulary operations and 13 inline operations per endpoint, plus a capability check for each configuration. The driver first verifies the contract and seven synthetic examples across the three FHIR releases. Identical warnings share one set of terminology probes. Only the fixed terminology and test controls enter the isolated service.

| Installed-vocabulary probe | Both endpoints returned | Consequence |
|---|---|---|
| Exact `BRIDGE_CONVERSION_REVIEW`, system including fragment, version `1.0.0` | Both validation results true, coding echoed exactly. Lookup returned the exact definition. | The dictionary is experimental. Keep the informational `MSG_EXPERIMENTAL` on CodeSystem validation. |
| Unrelated code or changed case | False, `invalid-code`. Membership also reports `not-in-vs`. | Reject. |
| Changed or stripped fragment, slash substituted for `#`, or Coding.version `1.0.1` | False, `not-found`. Membership also reports `not-in-vs`. | The named dictionary or version could not be resolved. Treat as unverified. |
| Coding.version omitted | Both true, returned `1.0.0`. | The original warning must supply its version. Reject the modified receipt. |
| ValueSet version `1.0.1` requested with the exact coding | True despite loading only `1.0.0`. | Pin the original expansion bytes. This response does not establish which ValueSet version was used. |
| ValueSet version `9.9.9` requested | HTTP 422, `OperationOutcome` with `not-found`. | No membership decision. |

In the **second, fresh instance** only a built-in language source was configured. Reference-only CodeSystem validation reported `not-found` before and after the inline tests. Supplying the experimental CodeSystem with the `codeSystem` parameter and the exact `coding` worked. An unrelated code failed. The expansion alone with `valueSet` and `coding` left the system unresolved. Adding the dictionary through the HL7 terminology ecosystem's `tx-resource` parameter succeeded. All eight coding cases then matched the installed membership results. The before and after probes do not establish a server's data retention policy.

## Reproduce locally

Use a local Linux amd64 Docker daemon at `/var/run/docker.sock` and Python 3.12. Run in the repository root. Initial acquisition requires registry and package access. Skip it when the locked cores in `POC_CACHE` and the exact image are already available.

```sh
set -eu
umask 077
export POC_CACHE="$(mktemp -d)"
python3 -IB formats/validation/validate.py --cache "$POC_CACHE" --fetch-only
docker --host=unix:///var/run/docker.sock pull --platform linux/amd64 \
  ghcr.io/healthintersections/fhirsmith@sha256:f16cca652f100d7732f3e12910627c8086d27ca9dc1f97e7d3ee0a3b3d67a4de
```

The following steps run without public terminology access.

```sh
set -eu
proof=$(mktemp -d)
python3 -IB validation/notice/test_terminology.py -v
python3 -IB validation/notice/validate_terminology.py > "$proof/terminology.json"
cmp validation/notice/terminology-evidence.json "$proof/terminology.json"
```

Each instance starts with `--network=none`, no published ports, no host mounts, a read-only root filesystem, a non-root user and temporary in-memory data. The runner disables tracking and package audit, limits time and memory and verifies both core archives before transfer. The [client](../../validation/notice/terminology.mjs) runs inside each container, uses fixed loopback paths and rejects redirects. No server, credential, input form or patient data is accepted as a command-line argument.

A mismatch or missing dependency fails the replay. Keep the original [offline HL7 checks](review.md#reproduce-the-evidence) as an independent step. HL7 Validator 7.0.10 refused the loopback HTTP metadata URL on both releases. The local service results here come from FHIR REST operations. The original receipt still has the `dom-6` narrative warning.

## Can I use an external service?

Yes, subject to provider policy and support for this particular dictionary. **Use a controlled FHIRsmith deployment for repeatable verification.** Preload both reviewed resources or first verify support for the inline parameters. Select a service with suitable authentication, retention, logging, location, licensing and availability commitments before any operational use.

| Candidate | Public evidence checked 19 December 2026 | Limitation |
|---|---|---|
| HL7 [R4](https://tx.fhir.org/r4/metadata) and [R5](https://tx.fhir.org/r5/metadata) | Both advertised FHIRsmith 1.2.1, lookup and both validation operations. | [HL7 usage guidance](https://github.com/FHIR/ig-registry/blob/master/tx-registry-doco.md#locations) reserves this ecosystem for design and publication. The R4B metadata request returned 404. |
| [HL7 Nordics R4](https://tx-nordics.fhir.org/fhir/r4/metadata) | The [Nordic registry](https://fhir.github.io/ig-registry/hl7-nordics-tx-servers.json) lists an R4 service. Its metadata identified Ontoserver 6.32.3. | Its [CodeSystem documentation](https://ontoserver.csiro.au/docs/6.32.3/api-fhir-codesystem.html) describes type-level validation against a known CodeSystem and rejects inline `codeSystem`. Arrange vocabulary management with the operator before relying on it. |
| Private FHIRsmith or licensed [Ontoserver](https://ontoserver.csiro.au/docs/6.32.4/api-fhir-codesystem.html) | An operator can control the terminology content. | Test the complete URI, exact versions, stored expansion, failure cases and retention policy on that particular deployment. |

Only public documentation, registries and capability metadata were read externally. No bridge vocabulary or validation request was sent to a public terminology service. No public endpoint was shown to host this code. The same software version can run with different content and policies. Do not send reports, forms or patient data. Keep all clinical conversion independent of external service availability.

See [ADR 0032](../../docs/adr/0032-warning-terminology.md) for source versions, interoperability limits and the second server comparison.
