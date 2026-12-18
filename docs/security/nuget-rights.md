# NuGet comparison rights review

**18 December 2026 UTC · Keep redistribution blocked.** All nine signed archives in the [.NET comparison lock](../../comparison/dotnet/packages.lock.json) matched the reviewed bytes and the locked content hashes. The [evidence](../../validation/readiness/rights/nuget/evidence.json) records exact package URLs, source links, hashes and findings for DotnetOpenEhr `2026.623.26-beta.0`. The [inventory](dependency-assessment.md) excludes these packages from runtime. Keep them in a private comparison cache. This review grants no legal or production clearance.

## What the files establish

The nine manifests matched the [comparison observations](../../comparison/results/dotnet.json), their dependencies and [SDK revision ebd243c](https://github.com/GinoCanessa/dotnet-openehr-sdk/tree/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b). Each archive includes the same [MIT licence](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/LICENSE). Retain the copyright and permission notice for any authorized copies.

| Inventory finding | Count | Archive and source evidence |
|---|---:|---|
| Notices | 7 | Archetypes, Bmm, Foundation, Odin, Rm, Templates and Templates.Abstractions declare MIT. |
| Embedded | 1 | Bmm.Rm declares `MIT AND Apache-2.0` and includes the [third-party notice](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Bmm.Rm/THIRD_PARTY_NOTICES.md). All four BASE 1.2.0 and six RM 1.1.0 schema payloads matched the [ITS-BMM revision](https://github.com/openEHR/specifications-ITS-BMM/tree/0003c592b2a74d6b3af21b0b43b3cc0e5e0ddd3c/components) it names. The archive lacks the full [Apache 2.0 licence](https://github.com/openEHR/specifications-ITS-BMM/blob/0003c592b2a74d6b3af21b0b43b3cc0e5e0ddd3c/LICENSE) and root [SDK NOTICE](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/NOTICE). Preserve applicable attribution, terms and change notices before any distribution. |
| Conflict | 1 | Terminology declares MIT and includes 14 JSON groups. Its source notice is absent from the archive. The dependency path runs from Templates through Archetypes to Terminology. |

## Terminology decision

The [NuGet manifest](https://api.nuget.org/v3-flatcontainer/dotnetopenehr.terminology/2026.623.26-beta.0/dotnetopenehr.terminology.nuspec) reflects the MIT default in [common.props](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/common.props). The [project](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Terminology/DotnetOpenEhr.Terminology.csproj) embeds the groups without overriding that default. All 14 payloads matched the [SDK JSON files](https://github.com/GinoCanessa/dotnet-openehr-sdk/tree/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Terminology/Groups). The [source notice](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Terminology/THIRD_PARTY_NOTICES.md) describes the package as `MIT AND Apache-2.0` and identifies specification tables as the source.

[Support Terminology 3.0.0](https://specifications.openehr.org/releases/TERM/Release-3.0.0/SupportTerminology.html) states CC BY-ND 3.0 and identifies a separate definitive computable representation. The [TERM release repository licence](https://github.com/openEHR/specifications-TERM/blob/d45ef3e21a05d3759101ae7bdb260e8193a3d0da/LICENSE) states CC BY-SA 3.0. [openEHR governance](https://openehr.org/governance/) distinguishes official specification text from recognised computable artefacts. The evidence identifies the JSON in this binary. It leaves open which grants cover its creation and redistribution. File format alone cannot establish recognition or permission.

**Exclude the dependency and embedded JSON from shipments.** Before any change, obtain the maintainer’s provenance and corrected package terms, and confirmation from the applicable rights holders covering the exact extraction, transformation, attribution and onward distribution. Document any required notices or share-alike obligations and seek owner review. No licence option was selected.

## Replay offline

From the repository root, run the [controls](../../validation/readiness/rights/nuget/test_nuget.py) and [reconciliation](../../validation/readiness/rights/nuget/check.py) with Python 3.12. These commands check the pinned review, lock, comparison declarations and licence queue. They require only the standard library and the checkout.

```sh
python3 -B validation/readiness/rights/nuget/test_nuget.py -v
python3 -B validation/readiness/rights/nuget/check.py
```

For the byte checks, use a private, quiescent [comparison package cache](../comparison/dotnet.md#reproduction) prepared during connected acquisition. Set `NUGET_PACKAGES` to its root. The first command reads the nine archives without installing them, extracting files or executing assemblies. The second repeats the separate repository signature verification using .NET SDK 10.0.405 and the observed NuGet.org certificate fingerprint. Use a cache containing just the comparison packages.

```sh
python3 -B validation/readiness/rights/nuget/check.py --packages "$NUGET_PACKAGES"
NUGET_CERT_REVOCATION_MODE=offline dotnet nuget verify --all \
  --certificate-fingerprint 1f4b311d9acc115c8dc8018b5a49e00fce6da8e2855f9f014ca6f34570bc482d \
  "$NUGET_PACKAGES"/dotnetopenehr.*/2026.623.26-beta.0/*.nupkg
```

All nine repository signatures passed in offline revocation mode. This leaves live revocation and author identity unverified. The Python replay checks the full signed archive SHA-256 first. For this ZIP layout, removing the final signature and its directory entry and rebuilding the end record reproduces the pre-signature SHA-512 in NuGet’s `contentHash`. The resource check matches names and length-prefixed payloads against pinned Git blob IDs. It leaves the assemblies unloaded and makes no claim of exhaustive binary analysis.

Revisit the dated sources and repeat archive and signature checks for any changed lock or package. Compare the new evidence and rights findings before updating the reviewed digest in `check.py`. Keep all third-party assets external.
