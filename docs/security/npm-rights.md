# npm archive and licence review

**2026-12-18 UTC · Keep redistribution and production blocked.** All 177 distinct npm archives matched their locked SHA-512, package name, version and licence declaration. The two `file-reference` findings now have a review of the actual terms. Both packages contain terminology data whose source editions and downstream permissions remain unresolved. Keep the packages, derived bundles and tables out of distributions.

## Scope

The [evidence](../../validation/readiness/rights/npm/evidence.json) covers 269 dependency entries across the [web](../../web/package-lock.json), [comparison](../../comparison/typescript/package-lock.json), [contracts](../../contracts/typescript/package-lock.json), [Refero](../../validation/helsenorge/refero/package-lock.json) and [Structor](../../validation/helsenorge/structor/package-lock.json) locks. The first Linux cache pass covered 139 archives. The second pass added the 38 missing platform options from [npm](https://registry.npmjs.org/), including 15 Rolldown bindings, 11 Parcel watchers, 10 Lightning CSS builds, fsevents and napi-windows-process-start-time. No archive remains supported solely by lock metadata.

The checks read 239,470,723 compressed bytes across the 177 archives without installing or executing packages. They do not verify the behaviour, signatures, provenance of compiled code or all embedded notices. The [SBOM and licence queue](dependency-assessment.md) retain the original declarations and scope. Only the Helsenorge Refero 26.0.14 test depends on these two packages, through Refero → fhirpath → ucum-lhc. Both are excluded from the bridge runtime.

## The two governing files

The exact `package/LICENSE.md` in each archive governs the software review. Preserve the original documents. Both describe BSD-based conditions, allow commercial and non-commercial use and redistribution of source or binaries with or without modification subject to conditions, and request acknowledgement in published research. Each disclaims warranties and liability. Neither permits using the names of NLM, LHNCBC, NIH or contributors to endorse or promote derived products without specific prior written permission. Keep the distinct terms and disclaimers with each component. A generic BSD label would omit obligations.

### [fhirpath 5.2.3](https://registry.npmjs.org/fhirpath/-/fhirpath-5.2.3.tgz)

`LICENSE.md` SHA-256 is `e3845fb19fe87896d697d9f350e90ad1c00255ffbf2882d843d3009e589a4dac`.

The file credits joint development to the Lister Hill National Center for Biomedical Communications (LHNCBC), part of the U.S. National Library of Medicine (NLM), and `niquola@gmail.com` (Health Samurai). It supplies no separate copyright line. Retain the **whole file** in source and include it with binary documentation or accompanying materials, including the developer and organization list, conditions and disclaimer.

Additional material in the same archive requires separate attention.

- `src/parser/antlr4-index.js` identifies a modified file © 2012–2017 The ANTLR Project. Its referenced `LICENSE.txt` is absent from both npm archives for fhirpath and antlr4. The [ANTLR 4.9.3 source licence](https://raw.githubusercontent.com/antlr/antlr4/4.9.3/LICENSE.txt) supplies BSD-3-Clause conditions and separate MIT terms for Mathias Bynens' two polyfills. Preserve copyright, terms, disclaimer and non-endorsement restrictions. Include the MIT notices for the polyfills identified in the ESM bundle.
- `src/deep-equal.js` contains a modified node-deep-equal implementation and MIT text. Reconcile the missing named copyright attribution and exact upstream revision. The ESM bundle also credits decimal.js 10.6.0 © 2025 Michael Mclaughlin. Preserve the complete MIT permission and copyright notice from its locked `LICENCE.md`.
- Check the included DSTU2, STU3, R4 and R5 FHIR context tables against the applicable HL7 and third-party terms. The ESM bundle also embeds unit data described below.

### [@lhncbc/ucum-lhc 7.1.10](https://registry.npmjs.org/@lhncbc/ucum-lhc/-/ucum-lhc-7.1.10.tgz)

`LICENSE.md` SHA-256 is `ce376744b303732fd459938dd06ae943bec8384310d7cf0e46250d10d96ac140`.

The Owner Notice describes development by LHNCBC at NLM with permission based on Regenstrief Institute content. It identifies LOINC © 1995–2016 Regenstrief Institute, Inc. and the LOINC Committee, and UCUM © 1995–2009 Regenstrief Institute, Inc. and the UCUM Organization. Preserve these historical notices and the LOINC trademark notice. **Prominently** display the Owner Notice, conditions and disclaimers in source and reproduce them prominently in binary documentation or accompanying materials. Include the UCUM warranty disclaimer. The notice makes applicable LOINC and UCUM terms additional conditions.

## Embedded terminology and unresolved rights

`package/data/ucumDefs.min.json` identifies UCUM data and selected LOINC combinations. It contains 24 prefix rows and 772 unit rows. The `source_` field marks 458 rows LOINC and 311 UCUM, with three blank. These are row labels, with no verified upstream release identifiers. Both `package/browser-dist/ucum-lhc.min.js` and fhirpath's `package/esm/fhirpath.mjs` contain the combined-data notice and unit records. Removing the JSON alone leaves embedded data in place.

Live requests for the package's [LOINC reference](https://loinc.org/terms-of-use), the published LOINC licence and the UCUM licence returned HTTP 403 during this follow-up. The review used previously retrieved publisher responses from 2026-12-18 whose raw SHA-256 values matched the [source ledger](../research/evidence/converters-sources.tsv). The [review record](../../validation/readiness/rights/npm/evidence.json) pins both responses and the separately retrieved ANTLR text. Confirm the applicable editions, the older LOINC link and any specific downstream permission with the rights holders.

- **[UCUM 1.2, December 2026](https://ucum.org/license)** identifies Regenstrief Institute, Inc. as owner. Sections 1.3, 2 and 3 cover interoperating applications and prohibit competing standards, dilution, changes of meaning, additions, deletions, modifications and derivative works. Whole-work reproduction or distribution requires copyright, licence and warranty-disclaimer notices and the licence text or link. Check authority for the combined and transformed rows. Interoperating with an unmodified instance does not settle this issue.
- **[LOINC, updated 2026-08-06](https://loinc.org/license/)** lists the Common UCUM Codes File in Group 3, © Regenstrief Institute, Inc. Establish which source files were used. Respect restrictions on competing standards, changed fields, translation, marks and endorsement. Full copies require the copyright notice, licence and version or release date. For incorporated portions check section 10's prescribed notice and placement, corresponding identifiers, display names, necessary relationship fields and third-party rights. The clinical-message exception cannot justify bundling a table.

Obtain a documented decision on provenance, modification, embedded copies, required attributions and redistribution before any packaging. The repository MIT licence and the developer's reported permission cannot establish these rights.

## Reproduce the review

Run from the repository root with Python 3.12. These standard-library checks require no registry, cache or credentials.

```sh
python3 -IB validation/readiness/rights/npm/check.py
python3 -IB -m unittest discover -s validation/readiness/rights/npm -v
```

The [checker](../../validation/readiness/rights/npm/check.py) pins the complete review and all ten manifests and locks, then reconciles the npm entries with the SBOM, licence queue, referenced licence hashes and terminology source ledger. The default mode verifies the record only. After an input change inspect the new archives, terms, platform list, scopes and exclusions before updating observations and their digest.

For a strict offline byte replay, point the following variables at trusted, private npm content-v2 caches with no concurrent writers. Add other cache roots as needed. All 177 archives are mandatory, even for unavailable platforms.

```sh
python3 -IB validation/readiness/rights/npm/check.py --npm-archives \
  "$NPM_CACHE" "$COMPARISON_CACHE/npm-cache" "$REFERO_CACHE" "$PLATFORM_CACHE"
```

During connected acquisition, if only the 38 listed platform archives are missing, omit `"$PLATFORM_CACHE"` and append `--fetch-platform`. This permits requests only for missing entries on the reviewed list at the official npm registry. The checker rejects redirects, changed sizes or digests and missing or changed manifests. It verifies one temporary download at a time and discards it. It leaves the supplied caches unchanged. Keep all archives, licence text and datasets outside the checkout.
