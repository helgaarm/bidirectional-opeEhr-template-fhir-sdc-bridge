# Rights for the Norwegian and Helsenorge context packages

**Reviewed 2026-12-18 UTC. Keep both archives out of distributions.** Both package manifests omit a licence. The [licence report](../../validation/readiness/supply/licences.tsv) keeps both findings as `missing`. The [SBOM](../../validation/readiness/supply/bridge.cdx.json) excludes them from runtime. The shared `helsenorge-data` use identifies the local check that reads them. Norwegian base profiles have an independent national scope.

The [evidence](../../validation/readiness/rights/helsenorge/evidence.json) records exact package URLs, SHA-256 digests, review scope and disposition. On the review date both downloads matched the [lock](../../profiles/helsenorge/packages.lock.json) and the version-specific SHA-512 integrity values from `packages2.fhir.org`. Neither that registry nor `packages.fhir.org` listed a `license` field for the selected versions. Both archives contained only JSON. No separate licence file or top-level rights field was found. Public access and absent fields leave the terms unresolved.

## Norwegian national context

[HL7 Norway no-basis 2.2.2](https://simplifier.net/packages/hl7.fhir.no.basis/2.2.2) was published on 2025-03-27. The [edition list](https://github.com/HL7Norway/basisprofiler-r4/blob/ae75ff9a7306f1f643f327531c7df8ca96b56d87/no-basis-fhir-ig-list.json) links this package to guide edition 2.2.2. Its [introduction](https://simplifier.net/guide/no-basis-entities-individuals?version=2.2.2) describes direct use and further profiling. The [archive](https://packages.fhir.org/hl7.fhir.no.basis/2.2.2) contains a draft `ImplementationGuide` at **2.2.0** with no licence field. The reviewed pages did not establish permission to redistribute the package.

The 72 JSON members include four populated CodeSystems with 25 top-level concepts, seven ValueSets and one ConceptMap. Three CodeSystems name copies of Skatteetaten lists for family relationships, marital status and parental responsibility in their publisher fields. A procedure profile and three example files mention the SNOMED CT URI. Such references require checking what content an output reproduces.

Before sharing any part, obtain the exact package terms from HL7 Norway and confirm coverage of profiles, examples, mappings, copied lists and any translations with the respective rights holders. The base profiles establish no Helsenorge workflow, language choice or access rule.

## Helsenorge test context

[HelsenorgeProfiler 2.5.40](https://simplifier.net/packages/no.nhn.fhir.helsenorge.profiles/2.5.40) was published on 2026-12-14. The [archive](https://packages.fhir.org/no.nhn.fhir.helsenorge.profiles/2.5.40) describes testing only and contains **no ImplementationGuide**. NHN's [draft guide](https://github.com/helsenorge/diverse_helsenorgeFhirProfiler/blob/6a845d9840aec7abec6f7a5e5a65d68a7aa4ec66/fsh-generated/resources/ImplementationGuide-no.nhn.fhir.helsenorge.profiles.json) declares CC0-1.0 at **2.5.8-beta**. The [publication list](https://github.com/helsenorge/diverse_helsenorgeFhirProfiler/blob/6a845d9840aec7abec6f7a5e5a65d68a7aa4ec66/package-list.json) names **2.4.5-beta**. Neither source establishes terms for 2.5.40.

The 106 JSON members include 19 ValueSets and 53 CodeSystems. Of these CodeSystems, 43 marked `complete` carry 425 top-level concepts and ten marked `not-present` include the ICD-10 entry. The service request category ValueSet includes three SNOMED CT codes with displays. The performer type ValueSet contains a SNOMED CT filter. Expanding that filter would introduce additional content. The checks perform no expansions.

Obtain NHN's terms for this exact archive and intended use. Check national code lists, examples and [SNOMED CT terms](https://www.snomed.org/get-snomed) separately, including edition, territory, displays, translations and downstream distribution. Keep the [project MIT licence](../../LICENSE), the [SDF package declaration](helsenorge-packages.md), draft guide metadata and [third-party content rights](licensing-analysis.md#terminology) separate. No service acceptance or production approval follows from this review.

## Offline verification

Run from the repository root with Python 3.12 and its standard library.

```sh
python3 -IB validation/readiness/rights/helsenorge/check.py
python3 -IB -m unittest discover -s validation/readiness/rights/helsenorge -v
```

The [checker](../../validation/readiness/rights/helsenorge/check.py) verifies the reviewed evidence digest and compares each package identity, hash, declaration and scope against the lock, SBOM and licence report. Web observations remain dated human evidence. The source hashes cover raw page or registry response bytes and GitHub file bytes at the stated commits. Dynamic page content can change between requests. Review the source, version and scope again before changing the evidence and its digest.

With the [prefilled private cache](helsenorge-packages.md#reproduce-the-inventory), also run the following offline.

```sh
python3 -IB validation/readiness/rights/helsenorge/check.py --cache "${POC_CACHE:-.cache/hl7}"
```

This mode uses the bounded [archive reader](../../validation/helsenorge/packages.py) to verify both downloads, manifests and selected definitions, then recomputes the archive observations. It counts JSON members, top-level `license`, `licence`, `licenses`, `copyright` or `copyrightLabel` fields by member, guide metadata, CodeSystem content and selected terminology indicators. The indicators measure literal URI mentions and ValueSet `compose.include` entries. They cannot identify every third-party right. Both modes and six tests passed on the review date. Neither mode fetches URLs, invokes services or writes archive contents.
