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

**Yes for design-time testing.** The [public trial](#public-trial) verified the unchanged code with HL7’s public service when the request supplied the dictionary. A developer can repeat those terminology checks without installing a local server. The bridge itself needs no terminology server to convert or display a notice. Keep a controlled deployment for reproducible validation. Use a service with appropriate authentication, retention, logging, location, licensing and availability commitments for operational use.

| Candidate | Public evidence checked 19 December 2026 | Limitation |
|---|---|---|
| HL7 [R4](https://tx.fhir.org/r4/metadata) and [R5](https://tx.fhir.org/r5/metadata) | Both ran FHIRsmith 1.2.1 and verified the supplied vocabulary. | [HL7 usage guidance](https://github.com/FHIR/ig-registry/blob/master/tx-registry-doco.md#locations) reserves this public ecosystem for design and publication. The [R4B metadata request](https://tx.fhir.org/r4b/metadata) returned 404. |
| [HAPI public test server](https://hapi.fhir.org/) | [R4](https://hapi.fhir.org/baseR4/metadata), [R4B](https://hapi.fhir.org/baseR4B/metadata) and [R5](https://hapi.fhir.org/baseR5/metadata) advertise terminology operations. | Test system only. The [R4B trial on 20 December](#hapi-r4b-trial) could not verify the vocabulary. |
| [HL7 Nordics R4](https://tx-nordics.fhir.org/fhir/r4/metadata) | The [Nordic registry](https://fhir.github.io/ig-registry/hl7-nordics-tx-servers.json) lists an R4 service. Its metadata identified Ontoserver 6.32.3. | Its [CodeSystem documentation](https://ontoserver.csiro.au/docs/6.32.3/api-fhir-codesystem.html) describes type-level validation against a known CodeSystem and rejects inline `codeSystem`. Arrange vocabulary management with the operator before relying on it. |
| Private FHIRsmith or licensed [Ontoserver](https://ontoserver.csiro.au/docs/6.32.4/api-fhir-codesystem.html) | An operator can control the terminology content. | Test the complete URI, exact versions, stored expansion, failure cases and retention policy on that particular deployment. |

Only HL7’s `tx.fhir.org` and HAPI’s `baseR4B` received the bridge vocabulary in the two approved trials. The other options were assessed from documentation and public metadata. Do not send reports, forms or patient data. A public server may retain requests. Its content and behavior can change.

## Public trial

On 19 December 2026, eight anonymous HTTPS POSTs tested the project vocabulary at `https://tx.fhir.org/r4` and `https://tx.fhir.org/r5`. Both advertised [CodeSystemAsParameter](https://hl7.org/fhir/uv/tx-ecosystem/en/requirements.html#passing-codesystem-resources-in-requests). Each check used a FHIR JSON `Parameters` body. Only the fixed coding, experimental one-concept dictionary with the exact English definition, and single-code ValueSet were used. The entire system URI, including `#conversion-notices`, was preserved.

| Body | Operation and parameters | Observed on R4 and R5 |
|---|---|---|
| `reference` | `CodeSystem/$validate-code` with `url`, `code`, `version` | HTTP 200, `result=false`, `not-found`. Neither endpoint could resolve the named dictionary from the reference alone. |
| `dictionary` | `CodeSystem/$validate-code` with `codeSystem` and `coding` | HTTP 200, `result=true`, exact system, code and version. The informational `MSG_EXPERIMENTAL` concerns the supplied CodeSystem. |
| `lookup` | `CodeSystem/$lookup` with `coding` and the dictionary as `tx-resource` | HTTP 200. The definition matched `details.text` exactly. The display was the code itself. |
| `membership` | `ValueSet/$validate-code` with `valueSet`, `coding` and the dictionary as `tx-resource` | HTTP 200, `result=true`, exact coding, no issues. |

The [evidence](../../validation/notice/public-terminology-evidence.json) records UTC times, request and response hashes and structured results. For each operation both endpoints returned identical response bytes. The caller supplied the meaning. This establishes compatibility with that vocabulary, without implying HL7 endorsement, registration or persistence. A returned coding version does not establish ValueSet version enforcement. Continue checking the full notice locally. These direct operations did not validate a complete `OperationOutcome` or run the HL7 CLI against a public server.

### Reproduce the request bytes offline

Use Python 3.12 from the repository root. The [helper](../../validation/notice/public_terminology.py) does not send requests. It accepts only the four names above for output. The tests check the recorded request hashes and reject changes to the coding and wording.

```sh
set -eu
umask 077
trial=$(mktemp -d)
python3 -IB validation/notice/test_public_terminology.py -v
for body in reference dictionary lookup membership
do
  python3 -IB validation/notice/public_terminology.py --request "$body" > "$trial/$body.json"
done
```

For an explicitly authorized repeat, inspect these files first. Check each endpoint’s `/metadata` and save the FHIR JSON as `r4-meta.json` or `r5-meta.json`. Use the table in order. POST only those reviewed bytes to the indicated operation under the matching base. Use `application/fhir+json` for Content-Type and Accept, TLS verification, no redirects, no credentials, a 35-second timeout and a 1 MiB response limit. Do not upload any resource for storage.

The offline capture check expects the four request files and metadata in the same private folder. For each release and body, save the raw response in e.g. `r4-dictionary.result`, the UTC start time in `r4-dictionary.time` (format `%Y-%m-%dT%H:%M:%SZ`) and curl’s `%{http_code} %{content_type} %{size_download}` in `r4-dictionary.status`. Run `python3 -IB validation/notice/public_terminology.py --capture "$trial"`. The checker expects the observed media type, FHIRsmith version and diagnostic pattern. Investigate any difference before accepting a new baseline. Hashes identify captured bytes and do not authenticate the remote service. Keep raw captures private.

See [ADR 0032](../../docs/adr/0032-warning-terminology.md) for source versions, interoperability limits and the second server comparison.

## HAPI R4B trial

**The warning remains unverified by this server.** On 20 December 2026 HAPI’s [public R4B endpoint](https://hapi.fhir.org/baseR4B/metadata) identified itself as FHIR 4.3.0, HAPI FHIR Server `8.13.10-SNAPSHOT/6bd250944e/2026-09-25`. The [seven observations](../../validation/notice/hapi-r4b-evidence.json) cover the same four request bodies used with HL7 R4 and R5 and three additional controls. The system, fragment, version, code and definition were unchanged. Only the bridge vocabulary was supplied. No resource was created or updated and no clinical data was sent.

| Requests | Response | Interpretation |
|---|---|---|
| `reference` and `setref` | HTTP 200, `Parameters.result=false`, unknown CodeSystem | Neither the CodeSystem URL with code and version nor the ValueSet URL with valueSetVersion and Coding established validity. The named vocabulary was unavailable. |
| `dictionary` | HTTP 400, `HAPI-0908` | The server required a CodeSystem ID or identifier despite receiving the inline CodeSystem and Coding. |
| `lookup` and `barelookup` | HTTP 404, `HAPI-1738` | Lookup with and without `tx-resource` returned identical bytes. No definition was retrieved. |
| `membership` and `baremembership` | HTTP 400, `HAPI-0901` | The inline ValueSet and Coding with and without `tx-resource` returned identical processing errors. Neither established membership. |

The advertised [validation operation](https://hapi.fhir.org/baseR4B/OperationDefinition/CodeSystemValueSet-it-validate-code) and [lookup operation](https://hapi.fhir.org/baseR4B/OperationDefinition/CodeSystem-t-lookup) omit `codeSystem`, `valueSet` and `tx-resource` as inputs. R4B makes acceptance of inline resources optional for [CodeSystem validation](https://hl7.org/fhir/R4B/codesystem-operation-validate-code.html) and [ValueSet validation](https://hl7.org/fhir/R4B/valueset-operation-validate-code.html). [Lookup](https://hl7.org/fhir/R4B/codesystem-operation-lookup.html) accepts a Coding. HAPI describes [R4B support](https://hapifhir.io/hapi-fhir/docs/getting_started/r4b.html) as experimental. This snapshot’s [CodeSystem handler](https://github.com/hapifhir/hapi-fhir/blob/6bd250944eae2fcb9c8de4048bfb4799d91d0132/hapi-fhir-jpaserver-base/src/main/java/ca/uhn/fhir/jpa/dao/JpaResourceDaoCodeSystem.java#L317-L378) and [ValueSet handler](https://github.com/hapifhir/hapi-fhir/blob/6bd250944eae2fcb9c8de4048bfb4799d91d0132/hapi-fhir-jpaserver-base/src/main/java/ca/uhn/fhir/jpa/dao/JpaResourceDaoValueSet.java#L219-L255) check for identifiers.

These findings do not establish an invalid code, a fragment handling defect, or the behavior of other deployments. Keep [local R4B profile validation](review.md) and exact host comparison. The public test service is unsuitable for this inline verification workflow.

### Check the HAPI evidence offline

Run `python3 -IB validation/notice/test_hapi_r4b.py -v` from the repository root. The [offline helper](../../validation/notice/hapi_r4b.py) accepts `--request NAME` to emit any of the seven reviewed bodies without sending it. It accepts `--capture DIRECTORY` to check saved responses against this snapshot. It has no network client.

For a separately authorized repeat, use the same HTTPS POST and capture rules as the [HL7 request guide](#reproduce-the-request-bytes-offline) with the HAPI R4B base, the operations in the evidence and the seven names above. Save the decompressed capability statement as `metadata.json` and each referenced OperationDefinition as its final path component plus `.json`. The capability statement alone needs a larger local read limit of 3 MiB. Use filenames such as `dictionary.json`, `dictionary.result`, `dictionary.status` and `dictionary.time` without a release prefix. Keep captures private. Reassess any change in server, operation definitions or response classification.
