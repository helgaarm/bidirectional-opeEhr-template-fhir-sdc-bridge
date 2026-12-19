"""Rebuild the inspection index from three local, byte-pinned HL7 archives."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import tarfile

# See docs/research/evidence/fhir-sources.csv and scripts/hl7-validator.lock.json.
PINS = {
    "3.0.0": "be5c3f0a7f82e072b40739e05fb68f3e58e44c9bd040cd901b1b55c62f23dca2",
    "4.0.0": "d785be8474c7ec7988e32e326430d9ca4aeb2cac4a1f195022e4d6f7dc5c5291",
    "4.0.1": "b090bf929e1f665cf2c91583720849695bc38d2892a7c5037c56cb00817fb091",
}


def choices(element):
    if element["max"] == "0":
        return []
    codes = [t["code"] for t in element["type"]]
    return sorted("value" + c[0].upper() + c[1:] for c in codes)


def extension(definition):
    """Keep only facts for structural review. Use fixed URLs, never slice labels as keys."""
    elements = {e["id"]: e for e in definition["snapshot"]["element"]}
    if elements["Extension.url"]["fixedUri"] != definition["url"] or any(
            c["type"] != "element" for c in definition["context"]):
        raise ValueError("unexpected context or identity")
    entry = {
        "status": definition["status"],
        "contexts": [c["expression"] for c in definition["context"]],
        "max": elements["Extension"]["max"],
        "values": choices(elements["Extension.value[x]"]),
    }
    if elements["Extension"].get("isModifier"):
        entry["modifier"] = True
    if not entry["values"]:
        parts = {}
        for key, element in elements.items():
            if not re.fullmatch(r"Extension\.extension:[^.]+", key):
                continue
            url = elements[key + ".url"]["fixedUri"]
            parts[url] = {"min": element["min"], "max": element["max"],
                          "values": choices(elements[key + ".value[x]"])}
        if not parts:
            raise ValueError("unresolved complex extension")
        entry["parts"] = parts
    return entry


def package(path, version):
    with path.open("rb") as src:
        data = src.read(6 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != PINS[version]:
        raise ValueError("unexpected archive digest")
    core = version == "4.0.1"
    expected = "hl7.fhir.r4.core" if core else "hl7.fhir.uv.sdc"
    result = {"name": expected, "sha256": PINS[version]}
    entries = {}
    profiles = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        meta = json.load(archive.extractfile("package/package.json"))
        if (meta["name"], meta["version"], meta["fhirVersions"]) != (expected, version, ["4.0.1"]):
            raise ValueError("unexpected package")
        for member in archive:
            match = re.fullmatch(r"package/StructureDefinition-([^/]+)\.json", member.name)
            if not match or not member.isfile():
                continue
            name = match.group(1)
            if core and not (name.startswith("questionnaire-") or name in {
                    "Questionnaire", "Extension", "translation", "ordinalValue", "variable", "regex"}):
                continue
            definition = json.load(archive.extractfile(member))
            url = definition["url"]
            if url in entries or url in profiles or definition["version"] != version:
                raise ValueError("duplicate or unversioned definition")
            if core and name == "Extension":
                result["valueChoices"] = choices(next(e for e in definition["snapshot"]["element"]
                                                      if e["id"] == "Extension.value[x]"))
            elif definition["type"] == "Extension":
                entries[url] = extension(definition)
            elif definition["type"] == "Questionnaire":
                profiles[url] = definition["status"]
    return dict(result, profiles=profiles, extensions=entries)


def render(sdc3, sdc4, r4):
    # A single row per canonical makes changed shape, context and status easy to diff.
    blocks = []
    for version, path in zip(PINS, (sdc3, sdc4, r4), strict=True):
        facts = package(path, version)
        rows = [f'    "{name}": {json.dumps(value)}' for name, value in facts.items()
                if name not in ("profiles", "extensions")]
        for group in ("profiles", "extensions"):
            lines = [f"      {json.dumps(url)}: {json.dumps(value)}"
                     for url, value in sorted(facts[group].items())]
            rows.append('    "' + group + '": {\n' + ',\n'.join(lines) + '\n    }')
        blocks.append('  "' + version + '": {\n' + ',\n'.join(rows) + '\n  }')
    return '{\n' + ',\n'.join(blocks) + '\n}\n'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("sdc3", "sdc4", "r4"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    print(render(args.sdc3, args.sdc4, args.r4), end="")
