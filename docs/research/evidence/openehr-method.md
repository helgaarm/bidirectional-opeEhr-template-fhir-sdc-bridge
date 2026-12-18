# openEHR evidence and search log

On 2026-12-18 UTC the [source register](openehr-sources.tsv) recorded 103 observations for the [ecosystem](../openehr-ecosystem.md) and [authoring tools](../template-authoring-tools.md) reports. These are 62 successful HTTP responses, 39 repository files retrieved through GitHub, and two inaccessible LinkEHR URLs. These counts refer to individual evidence records, including multiple documents per project. The register covers the cited material and highlighted access gaps. It excludes navigation pages, duplicate redirects and unsuccessful discovery guesses.

## Selection and follow-up

1. From the [specifications portal](https://specifications.openehr.org/releases), inspect component releases and document status labels. Follow the release-specific links for the RM, AM, services, query, terminology, formal languages and process entries. Read embedded references and compare AM with the implementation schemas. Review ITS-REST 1.0.3 alongside 1.1.0 to identify changes in SDT status. When a latest link resolves to development, retain that status. A released component can contain a development, trial or retired document.
2. From the [openEHR tools directory](https://openehr.org/build-on-openehr/directory/) and [developer guide](https://developer.openehr.org/tooling/), inspect the authoring, template, SDK and developer-tool pages, then follow selected project and vendor links. Check CKM landing pages and the international and Swedish source mirrors. Include authoring, compilation, validation, distribution, runtime exchange and documented AI features as separate roles. Where pages require a running application or authentication, limit the claim to the public material.
3. Use GitHub repository search with the terms below. Inspect the first page, up to ten results per query in the service's default order. Add repositories linked by the preceding guides. Follow relevant README links, documentation, manifests, changelogs and licence texts at the observed default-branch commit. Retain tools that provide relevant public evidence, including beta or old projects useful for comparison. Cross-standard converters are treated in [existing converters](../existing-converters.md). Empty repositories, unrelated applications and duplicate forks provide no implementation evidence.
4. Treat specification text as primary evidence for model meaning. A vendor or project claim describes advertised scope. Guides and downstream tools are secondary evidence for another product's capabilities. Where the available evidence conflicts or omits a version, retain the uncertainty and propose a concrete check. This was a bounded discovery review. No benchmark, formal certification or comprehensive market census was performed.

### GitHub queries

| Topic | Queries run |
|---|---|
| Modelling and governance | `openehr template`, `openehr adl`, `openehr template designer`, `openehr designer`, `openehr ckm mirror`, `CKM-mirror Norway` |
| Integration | `openehr language:C#`, `openehr .NET`, `openehr language:Typescript`, `openehr typescript template`, `openehr language:JavaScript`, `openehr language:Python` |
| Automation | `openehr archetype AI`, `openehr template AI`, `openehr template CLI` |

The two AI queries and the Norway mirror query returned no repositories in these searches. AI leads came instead from Python repository discovery and Better product pages. Lack of a search hit cannot rule out an available tool.

## Interpreting and reproducing a record

- The first column is the case-sensitive evidence ID. For formal specifications the edition and date refer to the parent component release. Some document headers show unresolved revision placeholders. For repository files the date is the UTC commit date, which may differ from the file's own last change. Guide and product page dates are unknown unless clearly displayed. The Workbench date is the guide's stated update. A copyright year is insufficient.
- For a registered HTTP source, retrieve the recorded URL with redirects enabled, retain the response bytes before parsing and compare SHA-256. For example, `curl --fail --location --output /tmp/openEHR-Template.xsd https://specifications.openehr.org/releases/ITS-XML/Release-2.0.0/components/AM/Release-1.4/Template.xsd` followed by `sha256sum /tmp/openEHR-Template.xsd` checks the top-level OPT XSD only. An independent XSD validation would also need pinned trusted copies of its transitive dependencies.
- For GitHub rows, open the commit-specific blob URL and retrieve the file at that revision. The `git-blob` value is the file object ID returned by GitHub. With matching repository object format, `git hash-object PATH` on the unmodified file can check it. A Git object ID includes the Git object header and differs from a raw file digest.
- A content change can reflect navigation, markup or an updated page. Reassess the relevant text and statuses before changing conclusions. An HTTP 200 for a JavaScript landing page confirms only that page. The HTTP 503 digests identify error responses and carry no product claims. The LinkEHR findings rely on openEHR's published guide and directory. Exact vendor versions and automation licences remain unresolved.

No specification text, third-party model corpus, tool binary or clinical record is redistributed by this evidence register. For example the AM overview and Simplified Formats carry CC BY-ND 3.0 notices, while the developer guide indicates CC BY-SA 4.0. Check each code, schema, model, terminology and documentation licence independently.
