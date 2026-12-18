# Which Helsenorge form definitions can we check?

**Evidence as of 2026-12-18 UTC.** The [package lock](../../profiles/helsenorge/packages.lock.json) identifies two published draft StructureDefinitions for FHIR R4 4.0.1. The newer NHN package and the Norwegian base package contain no StructureDefinition whose `type` is Questionnaire (Q) or QuestionnaireResponse (QR). The [independent HL7 checks](helsenorge-validation.md) found 15 errors in the draft definitions and their referenced extensions. None of these sources establishes what NHN accepts in production.

## Reproduce the inventory

From the repository root, prepare the cache once with Python 3.12 and curl. The download command accepts no form inputs. Set `POC_CACHE` to choose another cache directory, or pass `--cache PATH` to the verifier. The default is `.cache/hl7`.

```sh
python3 validation/helsenorge/packages.py --fetch
```

Run the [verifier](../../validation/helsenorge/packages.py) and [tests](../../validation/helsenorge/test_packages.py) offline.

```sh
python3 validation/helsenorge/packages.py
python3 -B validation/helsenorge/test_packages.py -v
```

The verifier checks the three archives, their manifests and **14 named StructureDefinitions**. It prints the lock digest, package identities and counts, plus two unresolved conflicts. It exits with an error on missing or changed bytes. On the review date a fresh download and a prefilled cache produced identical reports. All seven tests passed with the cache present. Without the SDF archive the integration test skips. The verifier itself still fails on any missing package.

Only `--fetch` requests missing archives, from three fixed HTTPS URLs without redirects. Each transfer uses a 45-second timeout and up to two retries. An existing corrupt file fails verification even in fetch mode. Use a fresh cache to retry without changing suspect files. The verifier checks the SHA-256 digest before opening the archive and bounds compressed and expanded sizes to 1 MiB and 2 MiB respectively. It permits at most 256 regular members of up to 256 KiB each, rejects duplicate paths and JSON keys, skips npm's incidental `package/false/` directory and inspects JSON in memory. It neither installs packages nor executes scripts, follows canonical URLs or extracts files onto disk.

## Distribution and artifact versions

| Distribution and registry date | StructureDefinitions | Evidence used |
| --- | ---: | --- |
| [`@helsenorge/fhir-sdf` 0.1.38](https://registry.npmjs.org/@helsenorge/fhir-sdf/-/fhir-sdf-0.1.38.tgz), 2021-09-30 | 29 | Q and QR, the nine local extensions referenced in their differentials, and a copy of HL7 itemControl for comparison. The [npm registry](https://registry.npmjs.org/@helsenorge%2ffhir-sdf) and [GitHub version file](https://github.com/helsenorge/fhir-sdf/blob/42c7c6e077ba0d79b54d9b5d3b3fae41ce0d745e/version.txt) identify 0.1.38. The manifest omits FHIR versions and dependencies. The selected definitions specify 4.0.1. |
| [`hl7.fhir.no.basis` 2.2.2](https://packages.fhir.org/hl7.fhir.no.basis/2.2.2), [created 2025-03-27](https://simplifier.net/packages/hl7.fhir.no.basis/2.2.2) | 35 | National context for referenced resources. For example, `http://hl7.no/fhir/StructureDefinition/no-basis-Patient` is version **2.0.10**. The package depends on `hl7.fhir.r4.core` 4.0.1. No local Patient is required or synthesized by this check. |
| [`no.nhn.fhir.helsenorge.profiles` 2.5.40](https://packages.fhir.org/no.nhn.fhir.helsenorge.profiles/2.5.40), [published 2026-12-14](https://packages2.fhir.org/packages/no.nhn.fhir.helsenorge.profiles) | 25 | The manifest designates this package for testing only. The extension `https://helsenorge.no/fhir/StructureDefinition/external-prefill-source` 1.0.0 has context Q and omits `status`. It describes a service, including an endpoint and HTTP method. The verifier never invokes it. |

The NHN manifest depends on `hl7.fhir.r4.core` 4.0.1, `hl7.fhir.uv.extensions.r4` 5.2.0, `hl7.fhir.no.basis` 2.2.2 and `hl7.terminology.r4` 7.1.0. The last differs from 6.2.0 in the [validator lock](../../scripts/hl7-validator.lock.json). These dependencies are inventory facts. The verifier downloads no transitive dependencies and the validator never loads either context package.

For the newer source search, the public FHIR registry [Helsenorge catalog](https://packages2.fhir.org/packages?name=helsenorge) also identified [`helsenorge.profiler` 2.0.3](https://packages.fhir.org/helsenorge.profiler/2.0.3), dated 2026-03-13, SHA-256 `a630d7ffb6d78a6d9d870cecc6fc7829de85e9e211e4efdb4906bfb6d317c379`. This test distribution had 24 StructureDefinitions and no Q or QR type. The [SDF query](https://packages2.fhir.org/packages?name=sdf) returned no packages. NHN's [GitHub configuration](https://github.com/helsenorge/diverse_helsenorgeFhirProfiler/blob/6a845d9840aec7abec6f7a5e5a65d68a7aa4ec66/sushi-config.yaml) said 2.5.8-beta and [package list](https://github.com/helsenorge/diverse_helsenorgeFhirProfiler/blob/6a845d9840aec7abec6f7a5e5a65d68a7aa4ec66/package-list.json) said 2.4.5-beta. The lock uses the released registry archive for the inventory. These searches cannot rule out another distribution or a private agreement.

## Draft constraints and unresolved differences

- [SDF Q XML](https://github.com/helsenorge/fhir-sdf/blob/42c7c6e077ba0d79b54d9b5d3b3fae41ce0d745e/resources/StructureDefinition/sdf-questionnaire-profile.xml) and the npm Q use `http://ehelse.no/fhir/StructureDefinition/sdf-Questionnaire`. The differential raises the minimum on `name` and `title` to one. The [Q documentation, revision 7](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2045444105), excludes url and reference item types. Its summary names draft and active status while its detail also lists retired and unknown. These additional restrictions do not appear in the npm differential.
- [SDF QR XML](https://github.com/helsenorge/fhir-sdf/blob/42c7c6e077ba0d79b54d9b5d3b3fae41ce0d745e/resources/StructureDefinition/sdf-questionnaireresponse-profile.xml) and the npm QR use `http://ehelse.no/fhir/StructureDefinition/sdf-QuestionnaireResponse`. The [QR documentation, revision 2](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2051506267), names **`http://hl7.org/fhir/StructureDefinition/sdf-QuestionnaireResponse`** and limits statuses to in-progress or completed. The QR differential contains only extension slicing and a maximum of one discretion extension.
- The [itemControl page, revision 3](https://helsenorge.atlassian.net/wiki/spaces/HELSENORGE/pages/2051768325), describes **`valueCoding`**. The npm definition and [R4 definition](https://hl7.org/fhir/R4/extension-questionnaire-itemcontrol.html) use **`valueCodeableConcept`**. The independent checks leave HL7 extension resolution to the validator's own packages.

Both form profiles derive from the corresponding R4 core resources and omit `StructureDefinition.version`. Do not append the npm release to their canonicals, rewrite source claims or infer `meta.profile`. Obtain the authoritative versions, lifecycle rules and accepted itemControl representation from NHN before asserting compatibility.

The [source ledger](evidence/fhir-helsenorge-sources.csv) records page revisions, observation times and hashes. The two prose comparisons in the lock are human observations. Replay checks the recorded differences against the downloaded definitions without querying the pages. The [broader source review](helsenorge.md) covers workflow and localization.

## Rights and scope

The npm manifest declares MIT. The two pinned context manifests omit a licence. The GitHub configuration for the draft guide lists CC0-1.0 for that project. Do not infer redistribution rights for the different published archive or any included national terminology from that declaration. The repository stores metadata and hashes. Keep downloaded packages in a private local cache and assess rights separately before redistribution.
