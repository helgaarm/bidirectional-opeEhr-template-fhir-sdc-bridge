# .NET comparison dependency notices

This MIT-licensed repository contains a runner and dependency references. The libraries, SDK, clinical models and terminology data remain external. The licence fields in the comparison result reflect the NuGet declarations for this exact lock, not legal clearance for embedded content.

## DotnetOpenEhr

All nine packages in [the lockfile](packages.lock.json) resolve to 2026.623.26-beta.0, revision [ebd243c](https://github.com/GinoCanessa/dotnet-openehr-sdk/tree/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b). The source code carries the [MIT licence](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/LICENSE).

## Bundled RM schemas

DotnetOpenEhr.Bmm.Rm declares MIT AND Apache-2.0. Its [third-party notices](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Bmm.Rm/THIRD_PARTY_NOTICES.md) identify [openEHR ITS-BMM commit 0003c592](https://github.com/openEHR/specifications-ITS-BMM/tree/0003c592b2a74d6b3af21b0b43b3cc0e5e0ddd3c), BASE 1.2.0 and RM 1.1.0. Preserve the applicable upstream copyright notices, [NOTICE](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/NOTICE) and [Apache 2.0 terms](https://www.apache.org/licenses/LICENSE-2.0) for any future authorized redistribution.

## Unresolved terminology rights

The [DotnetOpenEhr.Terminology NuGet manifest](https://api.nuget.org/v3-flatcontainer/dotnetopenehr.terminology/2026.623.26-beta.0/dotnetopenehr.terminology.nuspec) declares MIT. The [source notice](https://github.com/GinoCanessa/dotnet-openehr-sdk/blob/ebd243ccbd0e7a4bdde12c522d1e1ee4377e3b0b/src/DotnetOpenEhr.Terminology/THIRD_PARTY_NOTICES.md) describes the package as MIT AND Apache-2.0 and cites embedded JSON derived from [openEHR Support Terminology 3.0.0](https://specifications.openehr.org/releases/TERM/Release-3.0.0/SupportTerminology.html). The specification identifies [CC BY-ND 3.0](https://creativecommons.org/licenses/by-nd/3.0/). The restored terminology package did not include the source notice at its root. Obtain clarification from the maintainers and applicable rights holders before redistributing the dependency or its data. No embedded terms are copied into this runner.

## MIT licence text for DotnetOpenEhr

MIT License

Copyright (c) 2026 Gino Canessa and the DotnetOpenEhr SDK contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
