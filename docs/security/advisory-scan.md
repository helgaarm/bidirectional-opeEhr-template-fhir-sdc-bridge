# Dependency advisories for Milestone 10

**40 distinct advisories remain across seven locked package versions.** On 2026-12-18 at 15:17:21 UTC, OSV matched 10 high, 22 moderate and eight low advisories in optional readers, comparison tooling and the historical renderer replay. Keep these paths out of any production deployment pending remediation and review. The seven Java core packages and six base workbench packages returned no matches in this scan. No result establishes reachability, absence of vulnerabilities or permission to deploy.

The [scan record](../../validation/readiness/advisories/osv.json) ties matches to scopes, versions, input hashes and the digest of the ordered queries. The [severity table](../../validation/readiness/advisories/severity.tsv) gives the GitHub advisory ID, CVE alias, reviewed severity and upstream modification time for each finding. The [CycloneDX inventory](../../validation/readiness/supply/bridge.cdx.json) covers additional assets and tracks distribution scope separately.

## What needs attention

| Affected lock and package | High | Moderate | Low | Candidate to evaluate |
|---|---:|---:|---:|---|
| [Optional JVM readers](../../comparison/java/runtime.tsv) · Jackson core 2.19.4 | 3 | 1 | 0 | 2.22.4 |
| Same readers · Jackson databind 2.19.4 | 5 | 7 | 0 | 2.22.4 |
| Same readers · Guava 33.4.0-jre | 1 | 0 | 0 | 33.7.2-jre |
| Same readers · OpenTelemetry API 1.62.0 | 0 | 1 | 0 | 1.67.0 |
| [Historical Refero replay for Structor](../../validation/helsenorge/refero/structor/package-lock.json) · DOMPurify 3.3.2 | 1 | 11 | 7 | 3.5.0 |
| Same replay · csv-parse 4.16.3 | 0 | 1 | 0 | 7.0.2 |
| [TypeScript comparison](../../comparison/typescript/package-lock.json) · fast-xml-parser 5.11.2 | 0 | 1 | 1 | 5.12.1 |

These candidates were available on [Maven Central](https://repo.maven.apache.org/maven2/) or the [npm registry](https://registry.npmjs.org/) on the review date. Exact-version OSV queries returned no matches for them. Compatibility with each affected tree remains untested.

1. **Shared Java readers.** The [optional workbench](../../web/server/README.md) with `--formats`, [format CLI](../../scripts/formats.py) and [SDK instance checks](../../validation/instances/openehr/validate.py) can load the affected classpath. Review Jackson [parser limits](https://osv.dev/vulnerability/GHSA-r7wm-3cxj-wff9) and [type restrictions](https://osv.dev/vulnerability/GHSA-j3rv-43j4-c7qm), [Guava deserialization](https://osv.dev/vulnerability/GHSA-xxph-c9ww-hj94) and [trace-state parsing](https://osv.dev/vulnerability/GHSA-ccrj-gw8r-854m). Disable these paths outside trusted synthetic work. Align the Jackson 2.x and telemetry dependencies with their companion libraries, regenerate the lock and rerun comparison, format, reverse, instance and browser tests. Preserve the historical observations separately.
2. **Historical renderer.** Refero 24.1.2 specifically requires DOMPurify 3.3.2 as a peer. The [template sanitization advisory](https://osv.dev/vulnerability/GHSA-hrxw-jjj6-2g2j) has high severity. The [CSV finding](https://osv.dev/vulnerability/GHSA-8cw4-87c7-c6xx) affects a dependency of `@lhncbc/ucum-lhc` 5.0.4, which requests csv-parse 4.x. Keep this replay isolated to fixed synthetic fixtures. Move forward by testing compatible parent upgrades in a separate replay. Overriding those requirements changes the historical experiment. The [Refero 26.0.14 harness](../../validation/helsenorge/refero/package-lock.json) uses a separate tree.
3. **TypeScript comparison.** The [XML validation](https://osv.dev/vulnerability/GHSA-7cfw-w2rf-f3jc) and [stop-node parsing](https://osv.dev/vulnerability/GHSA-474x-hrwr-fgx4) findings concern CPU use. Review consumers of the external ehrtslib cache, relock and rerun the independent readers against bounded fixtures.

**Core change.** The [current classpath](../../core/dependencies.sha256) uses Jackson core and databind 2.22.4. The superseded 2.22.1 pair in revision `0d6bd0e` matched five high and two moderate advisories. These seven IDs still occur in the optional readers and are counted once above. The original classpath lock SHA-256 is `16655888608556ca86059a7fa2d48ce9a7d86ac83d4ed62624ad5b43c5d06375`. The scanner keeps the two prior versions as positive controls under `baseline`. They do not contribute to the current exit status.

## Coverage and limits

The scan queried **398 distinct current coordinates** and two controls. Duplicate installs, shared versions and JAR classifiers map to one query per ecosystem, name and version. The following counts describe entries before deduplication.

| Use | Inputs | Advisory matches |
|---|---|---:|
| Base runtime | Seven core JARs, six web packages including fonts | 0 |
| Optional readers and checks | 77 shared Java JARs, four additional SDK JARs, seven pinned Python packages for schemas and optional formats | 18 |
| Build and development | 49 web tools, two optional web type packages, one contract compiler, two direct Maven plugins, seven distinct workflow action pins | 0 |
| Independent comparison | Eight TypeScript dependencies and nine NuGet packages | 2 |
| Renderer checks | 143 Refero entries, 98 historical replay entries | 0 and 20 |
| HL7 validator | CLI 7.0.10 and 111 [manifest classpath entries](../../validation/readiness/advisories/validator-classpath.txt) from the SHA-256 verified local JAR | 0 |

The [scanner](../../validation/readiness/advisories/scan.py) maps workflow SHAs to release versions checked on 2026-12-18 against GitHub tags for [checkout](https://api.github.com/repos/actions/checkout/tags?per_page=100), [setup-java](https://api.github.com/repos/actions/setup-java/tags?per_page=100), [setup-node](https://api.github.com/repos/actions/setup-node/tags?per_page=100), [setup-python](https://api.github.com/repos/actions/setup-python/tags?per_page=100) and [setup-dotnet](https://api.github.com/repos/actions/setup-dotnet/tags?per_page=100). The `workflow-pins` digest covers unique sorted action references joined by LF. Separately, Microsoft's [.NET 10 release metadata](https://github.com/dotnet/core/blob/main/release-notes/10.0/releases.json) listed the pinned SDK 10.0.405 with runtime 10.0.16 as its latest 10.0 security release on that date.

A manifest describes dependencies but cannot establish which classes were bundled or loaded. No binary inspection of shaded, bundled, native or vendored libraries was performed. Remaining review includes browser and OS packages, actual JDK, Node, npm, Python and .NET installations, transitive build-plugin dependencies, action bundles and source archives such as ehrtslib and Structor. Models, schemas, profile data and terminology require independent review. OSV can lack records or version coverage for a package. Recheck current advisories and actual deployment artefacts before any release decision.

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

Exit **1** means one or more current matches, as observed here. Exit **0** means a complete run with no current matches. Exit **2** or any other failure, including external timeout, means incomplete evidence. Avoid replacing prior evidence with incomplete output. Review all changed matches and their scopes. To refresh the severity table, look up each distinct ID in OSV, for example [GHSA-7hhh-6rmp-j9qf](https://api.osv.dev/v1/vulns/GHSA-7hhh-6rmp-j9qf). Verify the ID, withdrawal status, affected versions and review status. Record aliases, `database_specific.severity` and `modified`. Escalate missing or inconsistent metadata for review.

The [OSV querybatch API](https://google.github.io/osv.dev/post-v1-querybatch/) documents pagination around 1,000 vulnerabilities per query or 3,000 across a batch. This run used four sequential batches of 100 queries. The scanner allows at most five such batches, 25 seconds per socket operation, 1 MiB per response, no redirects and no automatic retries. Throttling, pagination, unexpected response shapes, short batches or missing positive controls stop the run. Reassess withdrawn controls before changing them. The severity review used 40 separate public advisory records on 2026-12-18.
