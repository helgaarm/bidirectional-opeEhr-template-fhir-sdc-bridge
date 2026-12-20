"""Reconcile scoped evidence for this milestone. Never issue an approval or process patient files."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RECORD = HERE / "assessment.json"
SCANNER = runpy.run_path(str(HERE / "advisories/scan.py"))
RIGHTS = runpy.run_path(str(HERE / "rights/reconcile.py"))


def require(ok):
    if not ok:
        raise ValueError("Inconsistent evidence")


def fhir_counts(cases):
    """Separate expected negative cases and source defects from generated instances."""
    totals = {}
    for case in cases:
        kind = case["kind"]
        require(kind in ("fixture", "negative", "limit-probe", "definition"))
        require(case["matchedExpectation"] is True)
        counts = totals.setdefault(kind, Counter(cases=0, errors=0, warnings=0, information=0))
        counts["cases"] += 1
        errors = 0
        for key, count in case["messages"].items():
            level = key.split("/")[0]
            require(level in ("warning", "error", "information") and type(count) is int and count > 0)
            counts[{"warning": "warnings", "error": "errors", "information": "information"}[level]] += count
            if level == "error":
                errors += count
        if kind != "definition":
            require((errors > 0) == (kind == "negative"))
    require(totals)
    return totals


def fhir(file):
    require(file["fhir"] == "4.0.1" and file["http"] is False and file["terminologyServer"] is False)
    require(file["validator"] == json.loads((ROOT / "scripts/hl7-validator.lock.json").read_bytes())["validator"])
    if "runs" not in file:
        return fhir_counts(file["cases"])
    results = {}
    for run in file["runs"]:
        key = run.get("check") or run["sdcVersion"]
        require(key not in results)
        results[key] = fhir_counts(run["cases"])
    require(results)
    return results


def digest(path):
    require(path.is_file() and not path.is_symlink())
    return sha256(path.read_bytes()).hexdigest()


def source_digest():
    """Bind the review to selected implementation files without capturing build caches or user data."""
    sources = {}
    for pattern in ("core/src/main/**/*.java", "profiles/helsenorge/src/**/*.java", "profiles/helsenorge/*.json",
                    "formats/java/*.java", "formats/core/*.java", "formats/oet/reader.py", "schemas/*.json",
                    "mappings/**/*.json", "scripts/core.py", "scripts/formats.py", "scripts/data.py",
                    "scripts/helsenorge.py", "web/server/Workbench.java", "web/server/serve.py", "web/src/**/*.ts",
                    "web/src/**/*.tsx", "web/src/**/*.css", "web/vite.config.ts", "web/package-lock.json"):
        entries = {p.relative_to(ROOT).as_posix(): digest(p) for p in ROOT.glob(pattern)}
        require(entries)
        sources.update(entries)
    return sha256(json.dumps(sources, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def instances(rows, sdk):
    require(sdk["clinicalApproval"] is False and sdk["scope"] == "synthetic-instances")
    by_case = {}
    for name in ("medicines", "measurements"):
        sample = sdk["cases"][name]
        require(sample["compositionSha256"] == digest(ROOT / "examples/data" / name / "composition.json"))
        require(sample["optXsd"] == sample["xmlbeans"] == "valid")
        original = sample["original"]
        require(original["rmViolations"] == original["templateViolations"] == 0)
        require(all(original[key] == "matched" for key in ("readback", "directOpt", "numericPolicy")))
        controls = sample["controls"].values()
        require(len(controls) == {"medicines": 8, "measurements": 7}[name])
        missed = [c for c in controls if c["rmViolations"] == c["templateViolations"] == 0]
        require(all(any(c[key] != "matched" for key in ("directOpt", "numericPolicy", "readback")) for c in missed))
        by_case[name] = {"controls": len(controls), "undetectedBySdk": len(missed)}
    paths = {(r["case"], r["from"], r["via"]) for r in rows}
    expected = {(name, src, dst) for name in by_case for src in ("response", "response-xml")
                for dst in ("composition", "composition-xml", "flat")}
    expected.update((name, "composition", "response") for name in by_case)
    require(paths == expected and len(rows) == len(paths))
    for r in rows:
        folder = ROOT / "examples/data" / r["case"]
        source = {"response": "response.json", "response-xml": "response.xml", "composition": "composition.json"}
        require(r["sourceSha256"] == digest(folder / source[r["from"]]))
        require(r["contextSha256"] == digest(folder / "context.json"))
        require(r["mappingSha256"] == digest(folder / "mapping.json"))
        require(r["sourceReconstruction"] is False and r["clinicalEquivalence"] == "not-assessed"
                and r["behaviour"] == "not-assessed" and r["normalizedValuesAndStructure"] == "matched")
        require(r["sourceBytesEqual"] is (r["sourceSha256"] == r["returnedSha256"]))
    return {"matched": len(rows), "byteIdentical": sum(r["sourceBytesEqual"] for r in rows),
            "clinicalEquivalence": "not-assessed", "sdk": sdk["ehrbaseSdk"], "openEhrControls": by_case}


def registry_coverage(components, current):
    """Check the purl subset generated by this repository against the actual queries."""
    ecosystems = {"pkg:maven": "Maven", "pkg:npm": "npm", "pkg:nuget": "NuGet", "pkg:pypi": "PyPI"}
    count = 0
    for component in components:
        registry, value = component["purl"].split("/", 1)
        if registry in {"pkg:generic", "pkg:github"}:
            continue
        name, version = unquote(value.split("?", 1)[0]).rsplit("@", 1)
        if registry == "pkg:maven":
            name = name.replace("/", ":")
        require(version == component["version"] and (ecosystems[registry], name, version) in current)
        count += 1
    return count


def dependency_counts(osv, severity, bom):
    plan, scopes, _, controls = SCANNER["inventory"]()
    require(SCANNER["digest"](SCANNER["encode"](plan)) == SCANNER["REVIEWED_SHA256"])
    require(osv["source"] == SCANNER["ENDPOINT"] and all(osv[k] == v for k, v in plan.items()))
    current = {key for key, names in scopes.items() if names - {"baseline"}}
    seen = set()
    active = {}
    for hit in osv["matches"]:
        key = (hit["ecosystem"], hit["name"], hit["version"])
        require(key in scopes and key not in seen and hit["scopes"] == sorted(scopes[key]))
        seen.add(key)
        require(hit["ids"] and hit["ids"] == sorted(set(hit["ids"])))
        if key in controls:
            require(set(hit["ids"]) == controls[key])
        for scope in hit["scopes"]:
            if scope != "baseline":
                active.setdefault(scope, set()).update(hit["ids"])
    require(controls.keys() <= seen)
    historical = set().union(*controls.values())
    ids = set().union(*active.values())
    rows = list(csv.DictReader(severity.splitlines(), delimiter="\t"))
    grades = {r["id"]: r["severity"] for r in rows}
    require(len(rows) == len(grades) and set(grades) == historical | ids)
    require(set(grades.values()) <= {"LOW", "MODERATE", "HIGH", "CRITICAL"})
    components = bom["components"]
    require(bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.6")
    require(len(components) == len({item["bom-ref"] for item in components}))
    require(osv["entries"]["core"] + osv["entries"]["web"] == sum(c["scope"] == "required" for c in components))
    return {"sbomCoverage": bom["compositions"][0]["aggregate"], "scopeCounts": Counter(c["scope"] for c in components),
            "registryComponentsChecked": registry_coverage(components, current),
            "osvAsOf": osv["checkedAt"], "currentCoordinates": len(current), "matchedAdvisories": len(ids),
            "historicalControls": {"versions": len(controls), "matchedAdvisories": len(historical),
                                   "severity": Counter(grades[code] for code in historical)},
            "severity": Counter(grades[code] for code in ids),
            "advisoriesByScope": {k: len(active.get(k, ())) for k in sorted(osv["entries"]) if k != "baseline"}}


def open_requirements(image):
    requirements = ["qualified-independent-clinical-review", "secure-operating-environment",
                    "content-and-redistribution-rights", "ubuntu-image-security-recheck-before-distribution",
                    "supported-deployment-and-capacity", "per-mapping-conformance-and-owner-approval"]
    if image["usnPackageCandidates"]:
        requirements.append("ubuntu-image-security-updates")
    if image.get("unresolvedUbuntuCoverage", {}).get("packages"):
        requirements.append("ubuntu-unresolved-package-review")
    return requirements


def assessment():
    hashes = {}

    def evidence(path, raw=False):
        data = (ROOT / path).read_bytes()
        hashes[path] = sha256(data).hexdigest()
        return data.decode() if raw else json.loads(data)

    def read(path):
        return evidence("validation/" + path)

    def local(path):
        return read("readiness/" + path)

    models = evidence("docs/research/evidence/model-roundtrips.json")["cases"]
    require(sorted(m["case"] for m in models) == ["complex", "forward", "intake"])
    require(all(m["sourceReconstruction"] == "not-used" and m["semanticEquivalence"] == "unproven"
                and m["behaviouralEquivalence"] == "not-tested" for m in models))
    measure = local("performance/evidence.json")
    for path in ("scripts/hl7-validator.lock.json", "validation/readiness/supply/licences.tsv",
                 "scripts/locked_jars.py", "scripts/comparison-java.py", "validation/reverse/test_acquisition.py",
                 "scripts/prepare-xml-cache.py", "validation/reverse/test_xml_cache.py",
                 "comparison/java/runtime.tsv", "comparison/summary.json", "comparison/typescript/verify.mjs",
                 "validation/instances/openehr/runtime.tsv", "validation/readiness/advisories/baseline.json",
                 "validation/readiness/advisories/scan.py", "web/server/test_server.py",
                 "scripts/formats.py", "web/server/serve.py", "web/server/examples.json",
                 "validation/authoring/verify.py", "validation/authoring/validate.py",
                 "validation/authoring/readback.py", "validation/authoring/evidence.json",
                 "validation/authoring/standards.json", "examples/authoring/clinical-only.json",
                 "examples/authoring/symptom-history.json", "examples/authoring/episode-review.json",
                 "examples/authoring/paired-measurements.json",
                 "scripts/clinical-schemas.py", "validation/authoring/test_constraints.py",
                 "validation/authoring/constraints.json",
                 "scripts/scoped-schema.py", "validation/authoring/verify_scoped.py",
                 "validation/authoring/validate_scoped.py", "validation/authoring/test_validate_scoped.py",
                 "validation/authoring/scoped-evidence.json", "validation/authoring/scoped-standards.json",
                 "validation/authoring/UcumProbe.java", "validation/authoring/validate_scoped_terms.py",
                 "validation/authoring/test_validate_scoped_terms.py", "validation/authoring/scoped-terms.json",
                 "examples/scoped-inputs/independent.opt", "examples/scoped-inputs/independent.json",
                 "examples/scoped-manifests/independent-opt.json", "examples/scoped-manifests/independent-sdc.json",
                 "examples/clinical-models/activity-window.json", "examples/clinical-samples/activity-window.json",
                 "examples/clinical-models/paired-measurements.json", "examples/clinical-samples/paired-measurements.json",
                 "examples/clinical-models/episode-review.json", "examples/clinical-samples/episode-review.json",
                 "examples/clinical-models/family-history.json", "examples/clinical-samples/family-history.json",
                 "scripts/absence-schemas.py", "validation/authoring/verify_absence.py",
                 "validation/authoring/validate_absence.py", "validation/authoring/test_validate_absence.py",
                 "validation/authoring/absence-evidence.json", "validation/authoring/absence-standards.json",
                 "examples/absence-manifests/sdc.json", "examples/absence-manifests/opt.json",
                 "examples/absence-contexts/sdc.json", "examples/absence-contexts/opt.json",
                 "examples/absence-execution/family-history.json", "examples/absence-contexts/composition.json",
                 "schemas/absence-execution.schema.json", "validation/authoring/verify_composition.py",
                 "validation/authoring/validate_composition.py", "validation/authoring/test_validate_composition.py",
                 "validation/authoring/composition-evidence.json", "validation/authoring/composition-standards.json",
                 "validation/authoring/validate_family_repeats.py", "validation/authoring/family-repeats.json",
                 "validation/authoring/DvTextProbe.java", "validation/authoring/validate_dv_text.py",
                 "validation/authoring/test_validate_dv_text.py", "validation/authoring/dv-text-evidence.json",
                 "validation/authoring/verify_narrative.py", "validation/authoring/validate_narrative.py",
                 "validation/authoring/test_validate_narrative.py", "validation/authoring/narrative-standards.json",
                 "validation/authoring/family_fixtures.py", "validation/authoring/review_family.py",
                 "validation/authoring/family-review.json", "validation/authoring/test_independent_review.py",
                 "validation/authoring/validate_activity.py", "validation/authoring/activity-narrative.json",
                 "validation/authoring/validate_publication.py", "validation/authoring/publication-standards.json",
                 "validation/authoring/test_validate_publication.py", "validation/authoring/verify_publisher.py",
                 "validation/authoring/publisher-evidence.json",
                 "examples/family-interview/choices.json", "validation/authoring/verify_interview.py",
                 "validation/authoring/test_interview.py", "validation/authoring/interview-evidence.json",
                 "validation/authoring/InterviewMatrix.java", "validation/authoring/interview_matrix.mjs",
                 "validation/authoring/verify_independent_records.py", "validation/authoring/test_independent_records.py",
                 "validation/authoring/independent-records.json", "validation/authoring/verify_repeated_details.py",
                 "validation/authoring/repeated-details.json", "validation/authoring/verify_migration.py",
                 "validation/authoring/migration-review.json", "validation/authoring/test_migration.py",
                 "validation/authoring/review_rendered.mjs", "validation/authoring/rendered-review.json",
                 "validation/norway/sources.json", "validation/norway/validation.json",
                 "validation/norway/review.json", "validation/norway/review_items.py",
                 "validation/norway/verify_review.py", "validation/norway/verify_templates.py",
                 "validation/norway/package-evidence.json", "validation/norway/verify_package.py",
                 "validation/norway/chemistry.py", "validation/norway/chemistry_oet.py",
                 "validation/norway/owner_context.py", "validation/norway/r4_review.py",
                 "validation/norway/context-evidence.json", "validation/norway/verify_context.py",
                 "validation/norway/context_action.py", "validation/norway/context_authoring.py",
                 "validation/norway/context_bindings.py", "validation/norway/context_inventory.py",
                 "validation/norway/context_display.py", "validation/norway/context_rights.py",
                 "validation/norway/context_page.py", "validation/norway/check_pages.mjs",
                 "validation/norway/package_validator.py", "scripts/validate-questionnaires.py",
                 "validation/norway/acquire.py", "validation/norway/ckm.py", "validation/norway/terms.py",
                 "validation/norway/verify_archie.py", "validation/norway/ArchieAudit.java",
                 "validation/norway/chemistry-sources.json", "validation/norway/chemistry-history.json",
                 "validation/norway/chemistry_sources.py", "validation/norway/chemistry_history.py",
                 "validation/norway/chemistry_annotations.py", "validation/norway/locale/schema_probe.py",
                 "validation/norway/locale/SchemaProbe.java", "validation/norway/locale/check.py",
                 "validation/norway/locale/Probe.java", "validation/norway/locale/Probe.cs",
                 "validation/norway/locale/probe.mjs",
                 "validation/readiness/clinical/packet.py", "validation/readiness/clinical/packet.json",
                 "contracts/conversion-warning.json", "validation/notice/validate.py", "validation/notice/test_warning.py",
                 "contracts/conversion-warning-display.json", "validation/notice/check_clients.py", "validation/notice/evidence.json",
                 "profiles/conversion-warning/r4.json", "profiles/conversion-warning/r4b.json",
                 "profiles/conversion-warning/r5.json", "validation/notice/validate_profile.py",
                 "validation/notice/test_profile.py", "validation/notice/profile-evidence.json",
                 "profiles/conversion-warning/ValueSet-bridge-conversion-notices.json",
                 "profiles/conversion-warning/bound/r4.json", "profiles/conversion-warning/bound/r4b.json",
                 "profiles/conversion-warning/bound/r5.json", "profiles/conversion-warning/view/r4.json",
                 "profiles/conversion-warning/view/r4b.json", "profiles/conversion-warning/view/r5.json",
                 "validation/notice/validate_review.py", "validation/notice/test_review.py",
                 "validation/notice/review-evidence.json", "examples/notice/narrative.json",
                 "validation/notice/validate_terminology.py", "validation/notice/terminology.mjs",
                 "validation/notice/test_terminology.py", "validation/notice/terminology-evidence.json",
                 "validation/notice/public_terminology.py", "validation/notice/public-terminology-evidence.json",
                 "validation/notice/test_public_terminology.py",
                 "validation/notice/hapi_r4b.py", "validation/notice/test_hapi_r4b.py",
                 "validation/notice/hapi-r4b-evidence.json",
                 "validation/pilot/bridge.py", "validation/pilot/run.py", "validation/pilot/render.mjs",
                 "validation/pilot/sandbox.py", "validation/pilot/test_pilot.py", "validation/pilot/evidence.json",
                 "validation/pilot/independent.py", "validation/pilot/family_case.py",
                 "validation/pilot/observation_case.py", "validation/pilot/observation_drafts.py",
                 "validation/pilot/measurement_review.py", "validation/pilot/observation-policy.json",
                 "validation/pilot/clinical_validation.py", "validation/pilot/test_clinical_validation.py",
                 "validation/pilot/test_independent.py", "validation/pilot/independent-evidence.json",
                 "web/e2e/forms.spec.ts",
                 "examples/notice/BridgeNotice.java", "examples/notice/BridgeNotice.cs", "examples/notice/bridge-notice.mjs",
                 "validation/readiness/clinical/decisions.json", "validation/readiness/clinical/test_coding.py",
                 "validation/authoring/test_model_safety.py", "validation/semantic/test_model_conversion.py",
                 "validation/norway/test_coding_scope.py",
                 "validation/readiness/clinical/test_review.py", "validation/readiness/security/test_controls.py",
                 "validation/readiness/security/BoundaryChecks.java", "validation/readiness/performance/Benchmark.java",
                 "deployment/Dockerfile", "deployment/compile.sh", "deployment/runtime.mjs", "deployment/runtime.py",
                 "deployment/noble.py", "deployment/noble.lock.json", "deployment/install-noble.sh",
                 "deployment/reproducible.py"):
        hashes[path] = digest(ROOT / path)
    per_case = len(measure["collectionsByJvm"]) * measure["samplesPerCasePerJvm"]
    require(per_case > 0 and len(measure["cases"]) == 7 and
            all(item["calls"] == per_case for item in measure["cases"].values()))
    evidence("core/dependencies.sha256", raw=True)
    require(measure["coreLockSha256"] == hashes["core/dependencies.sha256"] and measure["mode"] == "sample")
    rebuild = local("rebuild-evidence.json")
    evidence("examples/conversion/generated-measurements.json")
    require(rebuild["matched"] is True and rebuild["cleanDirectories"] == 2
            and rebuild["exampleSha256"] == hashes["examples/conversion/generated-measurements.json"])
    inventory = dependency_counts(local("advisories/osv.json"),
                                  evidence("validation/readiness/advisories/severity.tsv", raw=True),
                                  local("supply/bridge.cdx.json"))
    sdk = read("instances/openehr/evidence.json")
    require(sdk["baseRuntimeLockSha256"] == read("reverse/evidence.json")["runtimeLockSha256"]
            == hashes["comparison/java/runtime.tsv"])
    require(sdk["extraRuntimeLockSha256"] == hashes["validation/instances/openehr/runtime.tsv"])
    packet = local("clinical/packet.json")
    require(Counter(case.split(".")[0] for case in packet["scenarios"]) == {"G3": 5, "G4": 4, "G5": 1, "G8": 3})
    for source in packet["sources"].values():
        path = ROOT / source["file"]
        require(path.resolve().is_relative_to(ROOT / "examples") and source["sha256"] == digest(path))
    generic = {name: fhir(read(name + "/fhir/evidence.json"))
               for name in ("instances", "workbench", "sdc", "semantic")}
    hn = {"sdf": fhir(read("helsenorge/fhir/evidence.json")),
          "editor": fhir(read("helsenorge/fhir/authoring-evidence.json"))}
    distribution = RIGHTS["reconcile"](evidence)
    return {
        "schemaVersion": 1, "asOf": "2026-12-19", "scope": "synthetic-offline-engineering",
        "selectedSourceSha256": source_digest(),
        "productionReady": False, "clinicalApproval": False, "releaseAuthorized": False,
        "distributionAuthorized": False, "distributionReview": distribution,
        "clinicalReview": {"status": "independent-review-required", "inputScenarios": len(packet["scenarios"]),
                           "counterexamples": [
            "event-after-authorship", "historical-time-in-separate-provenance",
            "current-use-and-retained-names", "conflicting-history-context"]},
        "openRequirements": open_requirements(distribution["syntheticImage"]),
        "modelTrips": [{k: m[k] for k in ("case", "direction", "sourceNodes", "aligned", "added", "dropped",
                                          "byteEqual", "semanticEquivalence")} for m in models],
        "instanceTrips": instances(read("instances/roundtrip.json"), sdk),
        "baseAndSelectedProfiles": generic,
        "expressionChecks": len(read("sdc/expressions/evidence.json")["checks"]),
        "optionalHelsenorge": {"status": "review-only", "nhnAcceptance": "unverified", **hn},
        "dependencies": inventory,
        "benchmarkCalls": len(measure["cases"]) * per_case,
        "rebuildScope": rebuild["scope"], "evidenceSha256": hashes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    opt = parser.add_mutually_exclusive_group()
    opt.add_argument("--check", action="store_true", help="Compare recorded evidence without claiming readiness")
    opt.add_argument("--require-production", action="store_true", help="Exit 2 for this blocked assessment")
    opt.add_argument("--require-distribution", action="store_true", help="Exit 2 for unresolved distribution rights")
    args = parser.parse_args()
    try:
        result = assessment()
        data = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
        if args.check or args.require_production or args.require_distribution:
            require(RECORD.read_bytes() == data)
            print("Engineering record reproduced. Product release, bundled distribution and production use are blocked.")
            return 0 if args.check else 2
        sys.stdout.buffer.write(data)
        return 0
    except (OSError, KeyError, TypeError, ValueError, IndexError, subprocess.SubprocessError):
        sys.exit("Evidence missing, changed or inconsistent. Review it before refreshing the record.")


if __name__ == "__main__":
    sys.exit(main())
