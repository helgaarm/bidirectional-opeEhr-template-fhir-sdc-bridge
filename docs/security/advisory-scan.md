# Dependency advisories for Milestone 10

**OSV returned no matches for the 421 current public package versions on 2026-12-18 at 16:56:12 UTC.** All nine historical controls returned the expected advisories. This check cannot establish that all vulnerabilities are known or that a deployment is safe. The [Ubuntu notice review](image-inventory.md#ubuntu-review) separately tracks the 19 December updates to seven installed binaries. Production remains blocked.

The [current report](../../validation/readiness/advisories/osv.json) records the input hashes, scope counts, query digest and every match. All matches belong exclusively to the historical `baseline` scope. The [CycloneDX inventory](../../validation/readiness/supply/bridge.cdx.json) tracks additional assets and distribution scope separately.

## What changed

The [earlier report](../../validation/readiness/advisories/baseline.json) is an exact copy of `validation/readiness/advisories/osv.json` at revision `0038b74fb0364858ad98e4e394d8eaf59e0b0a88`. On 2026-12-18 at 15:17:21 UTC, OSV matched **40 distinct advisories across seven then-active versions**. The [severity table](../../validation/readiness/advisories/severity.tsv) records ten high, 22 moderate and eight low findings from 40 reviewed GitHub advisories in OSV.

| Previous dependency and version | High | Moderate | Low | Current disposition |
|---|---:|---:|---:|---|
| [Optional JVM readers](../../comparison/java/runtime.tsv) · Jackson core 2.19.4 | 3 | 1 | 0 | 2.18.13 |
| Same readers · Jackson databind 2.19.4 | 5 | 7 | 0 | 2.18.13 |
| Same readers · Guava 33.4.0-jre | 1 | 0 | 0 | 33.7.2-jre |
| Same readers · OpenTelemetry API 1.62.0 | 0 | 1 | 0 | 1.67.0 |
| [TypeScript comparison](../../comparison/typescript/package-lock.json) · fast-xml-parser 5.11.2 | 0 | 1 | 1 | 5.12.1 |
| Historical Refero 24.1.2 replay · DOMPurify 3.3.2 | 1 | 11 | 7 | Replay retired |
| Same replay · csv-parse 4.16.3 | 0 | 1 | 0 | Replay retired |

The reader classpath uses the patched Jackson 2.18 branch because Archie 3.13.0 requires `PropertyNamingStrategy.SNAKE_CASE`, absent in databind 2.22.4. The [optional workbench](../../web/server/README.md) with `--formats`, [format CLI](../../scripts/formats.py) and [SDK instance checks](../../validation/instances/openehr/validate.py) can load the reader classpath. The seven-JAR [base Java lock](../../core/dependencies.sha256) separately uses Jackson core and databind 2.22.4.

The old 98-entry renderer lock pinned [DOMPurify 3.3.2](https://osv.dev/vulnerability/GHSA-hrxw-jjj6-2g2j) through Refero's peer requirement and [csv-parse 4.16.3](https://osv.dev/vulnerability/GHSA-8cw4-87c7-c6xx) through a transitive dependency. Retiring that replay removes those versions from current installation paths. Historical copies still contain the affected versions. The new [Structor mapper lock](../../validation/helsenorge/structor/package-lock.json) covers the mapper test only. [Refero 26.0.14](../../validation/helsenorge/refero/package-lock.json) remains a separate renderer test.

## Coverage and controls

The 542 current entries include development dependencies and optional npm platform packages. They resolve to 204 Maven, 177 npm, 17 crates.io, nine NuGet, seven PyPI and seven GitHub Actions versions. OSV gets one query per distinct ecosystem, name and version, including shared libraries and JARs with multiple classifiers.

| Scope | Entries before deduplication |
|---|---|
| Base runtime | Seven core JARs and six web packages including fonts |
| Optional readers and checks | 77 shared Java JARs, four additional SDK JARs and seven pinned Python packages for schemas and optional formats |
| Build and development | 49 web tools, two optional web type packages, one contract compiler, two direct Maven plugins and seven distinct workflow action pins |
| Independent comparison | Eight TypeScript dependencies and nine NuGet packages |
| Helsenorge tests | 143 Refero entries and 60 Structor mapper entries |
| HL7 validator | CLI 7.0.10 and 111 [manifest classpath entries](../../validation/readiness/advisories/validator-classpath.txt) from the SHA-256 verified JAR |
| Additional archive identities | 20 from the [Java archives](java-rights.md), 11 from the [validator](validator-rights.md) and 17 from [rpds-py](licensing-follow-up.md). FastDoubleParser 2.0.1 occurs in two scopes. |

The [first follow-up](https://github.com/helgaarm/bidirectional-opeEhr-template-fhir-sdc-bridge/blob/bcf8178de1d3e693ded3d5ff78f974423e006d20/validation/readiness/advisories/osv.json) covered 374 current versions. Binary and embedded manifest review added 47 distinct identities. ICU build modules can be internal. Presence in a crate manifest or a relocated class cannot prove version-level coverage by OSV or exploitability.

The [scanner](../../validation/readiness/advisories/scan.py) verifies the exact baseline bytes against SHA-256 `1de2117c11379052f664294f5ac5bca9f949397f1af223bc1a300a2ae4b5a611`. The previous scan covered 398 distinct versions in the locks at that time plus two superseded Jackson 2.22.1 controls from revision `0d6bd0e`. The new count reflects changed versions, shared dependencies and a smaller mapper lock. Every formerly matched version remains in the query as a positive control. The previous seven versions yielded 40 IDs. The two older Jackson versions yielded seven of those same IDs. This gives nine controls, 47 version–advisory pairs and 40 distinct IDs.

A known-positive version starts each batch. The scanner requires every previous ID on the corresponding version. If a version returns to any current lock, it retains that scope alongside `baseline` and its findings fail the scan. Only matches scoped exclusively to `baseline` are historical. The offline tests check both a simulated new finding and a reintroduced version. They also reject a restored Refero 24 replay manifest or lock, a missing scope and a recorded report with a current finding.

## Limits

The scanner maps workflow SHAs to release versions checked on 2026-12-18 against GitHub tags for [checkout](https://api.github.com/repos/actions/checkout/tags?per_page=100), [setup-java](https://api.github.com/repos/actions/setup-java/tags?per_page=100), [setup-node](https://api.github.com/repos/actions/setup-node/tags?per_page=100), [setup-python](https://api.github.com/repos/actions/setup-python/tags?per_page=100) and [setup-dotnet](https://api.github.com/repos/actions/setup-dotnet/tags?per_page=100). The `workflow-pins` digest covers unique sorted action references joined by LF. Separately, Microsoft's [.NET 10 release metadata](https://github.com/dotnet/core/blob/main/release-notes/10.0/releases.json) listed the pinned SDK 10.0.405 with runtime 10.0.16 as its latest 10.0 security release on that date.

The [archive review](licensing-follow-up.md) combines selected member checks, POM declarations, source notices and a wheel's own SBOM. Remaining work includes unversioned or statically linked code, browser and host software, CI tooling internals, build plugin transitives, project source archives and all actual deployment layers. No OSV match can be inferred for an unqueried asset. The separate [Ubuntu comparison](image-inventory.md#ubuntu-review) is limited to the pinned container and published dpkg version thresholds.

## Repeat the assessment

Run from the repository root on Linux with Python 3.12. The following commands operate offline. The tests check the recorded coverage and failure handling. They cannot refresh an advisory database.

```sh
umask 077
work=$(mktemp -d)
scan=validation/readiness/advisories/scan.py
python3 -IB -m unittest discover -s validation/readiness/advisories -v
python3 -IB "$scan" --plan > "$work/plan.json"
```

To reproduce the validator metadata, use the [pinned validator](../../scripts/hl7-validator.lock.json) already in a private cache. This reads its manifest without running Java.

```sh
python3 -IB "$scan" --classpath "$POC_CACHE/validator_cli.jar" > "$work/classpath.txt"
cmp "$work/classpath.txt" validation/readiness/advisories/validator-classpath.txt
```

Review the plan locally after any lock change. Confirm every new name and version is public before updating `REVIEWED_SHA256` from `reviewSha256`. The digest binds source hashes, counts and the complete query list. Keep private packages out of this scan. The only online mode sends public ecosystem, package name and version to a fixed HTTPS endpoint. It excludes project roots, source, paths, credentials, definitions and patient data.

```sh
timeout 160s python3 -IB "$scan" --scan > "$work/osv.json"
```

Exit **0** means a complete run with no current matches, as observed here. Exit **1** means one or more current matches. Exit **2** or any other failure, including external timeout, means incomplete evidence. Avoid replacing prior evidence with incomplete output. Review all changed matches and their scopes. Preserve the previous report and the historical severity rows. To refresh the severity table, look up each distinct ID in OSV, for example [GHSA-7hhh-6rmp-j9qf](https://api.osv.dev/v1/vulns/GHSA-7hhh-6rmp-j9qf). Verify the ID, withdrawal status, affected versions and review status. Record aliases, `database_specific.severity` and `modified`. Escalate missing or inconsistent metadata for review.

The [OSV querybatch API](https://google.github.io/osv.dev/post-v1-querybatch/) documents pagination around 1,000 vulnerabilities per query or 3,000 across a batch. This run used five sequential batches of 100, 100, 100, 100 and 30 queries. The scanner allows at most five batches of 100, 25 seconds per socket operation, 1 MiB per response, no redirects and no automatic retries. Throttling, pagination, unexpected response shapes, short batches or missing positive controls stop the run. Reassess withdrawn controls before changing them. The severity review used 40 separate public advisory records on 2026-12-18.
