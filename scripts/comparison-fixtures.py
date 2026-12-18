#!/usr/bin/env python3
"""Prepare deterministic, hash-locked XML inputs for the three OPT comparison runners."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "comparison" / "fixtures"
NS = "http://schemas.openehr.org/v1"
CASE_IDS = ("02-synthetic", "03-finite", "04-units", "05-optional", "06-codes",
            "07-missing-id", "08-wrong-namespace", "09-malformed", "10-doctype",
            "11-unknown-type", "12-no-description")


def field(parent, name, value=None, **attrs):
    e = ET.SubElement(parent, name, attrs)
    if value is not None:
        e.text = str(value)
    return e


def interval(parent, name, lower, upper, lower_closed=True, upper_closed=True):
    e = field(parent, name)
    field(e, "lower_included", str(lower_closed).lower())
    if upper is not None:
        field(e, "upper_included", str(upper_closed).lower())
    field(e, "lower_unbounded", "false")
    field(e, "upper_unbounded", str(upper is None).lower())
    field(e, "lower", lower)
    if upper is not None:
        field(e, "upper", upper)


def constraint(node, rm_type, code="", counts=(1, 1)):
    field(node, "rm_type_name", rm_type)
    interval(node, "occurrences", *counts)
    field(node, "node_id", code)


def member(parent, name, rm_type, code="", *, kind="C_COMPLEX_OBJECT",
           counts=(1, 1), multiple=False, optional=False):
    attr_type = "C_MULTIPLE_ATTRIBUTE" if multiple else "C_SINGLE_ATTRIBUTE"
    attr = field(parent, "attributes", **{"xsi:type": attr_type})
    field(attr, "rm_attribute_name", name)
    interval(attr, "existence", 0 if optional else 1, 1)
    node = field(attr, "children", **{"xsi:type": kind})
    constraint(node, rm_type, code, counts)
    if multiple:
        cardinality = field(attr, "cardinality")
        field(cardinality, "is_ordered", "true")
        field(cardinality, "is_unique", "false")
        interval(cardinality, "interval", 0 if optional else 1, None)
    return node


def terms(node, names):
    for index, name in enumerate(names):
        term = field(node, "term_definitions", code=f"at{index:04d}")
        field(term, "items", name, id="text")
        field(term, "items", f"Synthetic {name}", id="description")


def synthetic(case_id):
    """Invented measurement constraints only. No clinical model content is copied."""
    bad_namespace = case_id == "08-wrong-namespace"
    root = ET.Element("template", {
        "xmlns": "urn:bridge:wrong" if bad_namespace else NS,
        "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
    })
    language = field(root, "language")
    field(field(language, "terminology_id"), "value", "ISO_639-1")
    field(language, "code_string", "en")
    if case_id != "12-no-description":
        desc = field(root, "description")
        field(desc, "original_author", "Bridge test", id="Original Author")
        field(desc, "lifecycle_state", "Initial")
        details = field(desc, "details")
        lang = field(details, "language")
        field(field(lang, "terminology_id"), "value", "ISO_639-1")
        field(lang, "code_string", "en")
        field(details, "purpose", "Synthetic parser comparison")
    if case_id != "07-missing-id":
        field(field(root, "template_id"), "value", f"bridge.{case_id}.v1")
    field(root, "concept", "Comparison sample")
    definition = field(root, "definition")
    constraint(definition, "COMPOSITION", "at0000")
    optional = case_id == "05-optional"
    obs = member(definition, "content", "OBSERVATION", "at0000",
                 kind="C_ARCHETYPE_ROOT", multiple=True, optional=optional,
                 counts=(0, None) if optional else (1, 1))
    history = member(obs, "data", "HISTORY", "at0001")
    event = member(history, "events", "EVENT", "at0002", multiple=True,
                   counts=(2, 4) if case_id == "03-finite" else (1, 1))
    tree = member(event, "data", "ITEM_TREE", "at0003")
    item = member(tree, "items", "ELEMENT", "at0004", multiple=True, optional=optional,
                  counts=(0, 1) if optional else (1, 1))
    names = ["Sample", "History", "Event", "Samples", "Sample value"]
    if case_id == "06-codes":
        value = member(item, "value", "DV_CODED_TEXT")
        code = member(value, "defining_code", "CODE_PHRASE", kind="C_CODE_PHRASE")
        field(field(code, "terminology_id"), "value", "local")
        for option in ("at0005", "at0006"):
            field(code, "code_list", option)
        names += ["Option A", "Option B"]
    else:
        value = member(item, "value", "DV_QUANTITY", kind="C_DV_QUANTITY")
        bounds = [("m", 0, 10, True, True, 2)]
        if case_id == "04-units":
            bounds = [("m", 0, 10, False, True, 2), ("cm", 1, 950, True, False, 0)]
        for unit, low, high, low_incl, high_incl, precision in bounds:
            entry = field(value, "list")
            interval(entry, "magnitude", low, high, low_incl, high_incl)
            interval(entry, "precision", precision, precision)
            field(entry, "units", unit)
    field(field(obs, "archetype_id"), "value", "openEHR-EHR-OBSERVATION.bridge_sample.v1")
    terms(obs, names)
    field(field(definition, "archetype_id"), "value", "openEHR-EHR-COMPOSITION.bridge_sample.v1")
    terms(definition, ["Sample document"])
    ET.indent(root, space="  ")
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    if case_id == "11-unknown-type":
        return xml.replace(b'xsi:type="C_DV_QUANTITY"', b'xsi:type="C_BRIDGE_UNKNOWN"')
    if case_id == "09-malformed":
        return xml.replace(b"</template>", b"</wrong>")
    if case_id == "10-doctype":
        # No file, URL, protocol handler or real resource is needed for this guard test.
        sentinel = b'<!DOCTYPE template [<!ENTITY probe SYSTEM "urn:bridge:inert-sentinel">]>\n'
        xml = xml.replace(b"<template ", sentinel + b"<template ")
        xml = xml.replace(b"Comparison sample", b"&probe;")
    return xml


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, message):
    if not condition:
        raise ValueError(message)


def prepare_sources(cache, lock, fetch):
    # Only these seven artefacts qualify. Never follow an address supplied by an OPT.
    sdk = ("https://raw.githubusercontent.com/ehrbase/openEHR_SDK/"
           "53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/")
    schema_dir = "https://specifications.openehr.org/releases/ITS-XML/Release-1.0.2/components/ALL/"
    allowed = {
        "inputs/ehrbase_multi_occurrence.de.opt": sdk + "operationaltemplate/ehrbase_multi_occurrence.de.opt",
        "inputs/multi_occurrence.json": sdk + "webtemplate/multi_occurrence.json",
        **{f"v1/{name}.xsd": f"{schema_dir}{name}.xsd"
           for name in ("Template", "OpenehrProfile", "Archetype", "Resource", "BaseTypes")},
    }
    check(allowed == {k: v["url"] for k, v in lock["pins"].items()}, "Unexpected source list")
    loaded = {}
    for relative, url in allowed.items():
        path = cache / relative
        check(not path.is_symlink(), f"Refusing symlink at {relative}")
        if path.is_file():
            data = path.read_bytes()
        else:
            check(fetch, f"Missing {relative}. Populate the cache with --fetch.")
            data = subprocess.check_output([
                "curl", "-qfsS", "--proto", "=https", "--max-time", "60", "--retry", "3",
                "--max-filesize", "2000000", url,
            ])
        check(digest(data) == lock["pins"][relative]["sha256"], f"Hash mismatch for {relative}")
        if not path.exists():
            with path.open("xb") as out:
                out.write(data)
        loaded[relative] = data
    return loaded


def load_schema(sources):
    class PinnedResolver(etree.Resolver):
        def resolve(self, url, public_id, context):
            key = url.removeprefix("memory:///")
            check(key.startswith("v1/") and key in sources, "Unpinned schema dependency")
            return self.resolve_string(sources[key], context, base_url=url)

    parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    parser.resolvers.add(PinnedResolver())
    document = etree.fromstring(sources["v1/Template.xsd"], parser, base_url="memory:///v1/Template.xsd")
    return etree.XMLSchema(document)


def counts(interval_node):
    return {
        "min": int(interval_node.findtext("lower")),
        "max": (-1 if interval_node.findtext("upper_unbounded") == "true"
                else int(interval_node.findtext("upper"))),
    }


def verify_probes(xml, expected):
    """Check the manually specified probes directly in each hash-pinned XML tree."""
    for el in xml.iter(etree.Element):
        el.tag = etree.QName(el).localname
    definition = xml.find("definition")
    check(xml.findtext("template_id/value") == expected["templateId"], "Template identifier drift")
    check(definition.findtext("rm_type_name") == expected["rootRmType"], "Root type drift")
    for probe in expected["nodes"]:
        obj = definition
        for step in probe["path"].lstrip("/").split("/"):
            attrs = [a for a in obj.findall("attributes") if a.findtext("rm_attribute_name") == step]
            check(len(attrs) == 1, "Target attribute missing or ambiguous")
            attr = attrs[0]
            children = attr.findall("children")
            check(len(children) == 1, "Target child missing or ambiguous")
            obj = children[0]
        found = {"path": probe["path"], "rmType": obj.findtext("rm_type_name"),
                 "existence": counts(attr.find("existence")), **counts(obj.find("occurrences"))}
        if obj.findtext("node_id"):
            found["nodeId"] = obj.findtext("node_id")
        if attr.find("cardinality") is not None:
            found["cardinality"] = counts(attr.find("cardinality/interval"))
        if obj.find("code_list") is not None:
            check(obj.findtext("terminology_id/value") == "local", "Unexpected code scope")
            found["codes"] = [v.text for v in obj.findall("code_list")]
        if obj.find("list") is not None:
            found["units"] = []
            for item in obj.findall("list"):
                mag = item.find("magnitude")
                precision = counts(item.find("precision"))
                check(precision["min"] == precision["max"], "Expected exact precision")
                found["units"].append({
                    "unit": item.findtext("units"), **counts(mag),
                    "minInclusive": mag.findtext("lower_included") == "true",
                    "maxInclusive": mag.findtext("upper_included") == "true",
                    "precision": precision["min"],
                })
        check(found == probe, f"Mismatch in {expected['templateId']} probe at {probe['path']}")


def verify_pair(opt, wt, expected):
    """Check the shared identifier and the chosen WT path and range against the OPT probes."""
    check(wt["templateId"] == expected["templateId"], "Web Template ID mismatch")
    check(wt["tree"]["rmType"] == expected["rootRmType"], "Web Template root mismatch")
    path = ("/content[openEHR-EHR-OBSERVATION.body_temperature.v2]/data[at0002]/events[at0003]"
            "/data[at0001]/items[at0004]/value")

    # Build the predicate-bearing path from the source itself, including intermediary
    # nodes outside the four parser probes. No path is supplied by a runner.
    parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    node = etree.fromstring(opt, parser).find(f"{{{NS}}}definition")
    observed = ""
    for step in ("content", "data", "events", "data", "items", "value"):
        attr, = [a for a in node.findall(f"{{{NS}}}attributes")
                 if a.findtext(f"{{{NS}}}rm_attribute_name") == step]
        node, = attr.findall(f"{{{NS}}}children")
        key = node.findtext(f"{{{NS}}}archetype_id/{{{NS}}}value") or node.findtext(f"{{{NS}}}node_id")
        observed += "/" + step + (f"[{key}]" if key else "")
    check(observed == path, "OPT temperature path mismatch")

    def walk(node):
        yield node
        for child in node.get("children", []):
            yield from walk(child)

    target, = [node for node in walk(wt["tree"]) if node.get("aqlPath") == path]
    check(target["rmType"] == "DV_QUANTITY" and target["nodeId"] == "at0004", "WT node mismatch")
    units, = [i["list"] for i in target["inputs"] if i.get("suffix") == "unit"]
    for item, unit in zip(units, expected["nodes"][-1]["units"], strict=True):
        check(item["value"] == unit["unit"], "WT unit mismatch")
        check(item["validation"]["range"] == {
            "min": unit["min"], "minOp": ">=" if unit["minInclusive"] else ">",
            "max": unit["max"], "maxOp": "<=" if unit["maxInclusive"] else "<",
        }, "WT range mismatch")
        check(item["validation"]["precision"] == {
            "min": unit["precision"], "max": unit["precision"], "minOp": ">=", "maxOp": "<=",
        }, "WT precision mismatch")


def validate(data, schema, expected):
    # The corpus is pinned, UTF-8 only. No DTD is given to the parser.
    if "<!DOCTYPE" in data.decode("utf-8-sig"):
        result = {"xml": "doctype-blocked", "xsd": "not-run"}
    else:
        parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
        try:
            xml = etree.fromstring(data, parser)
        except etree.XMLSyntaxError:
            result = {"xml": "malformed", "xsd": "not-run"}
        else:
            if schema.validate(xml):
                verify_probes(xml, expected)
                result = {"xml": "well-formed", "xsd": "valid", "probes": len(expected["nodes"])}
            else:
                result = {"xml": "well-formed", "xsd": "invalid",
                          "errors": [e.type_name for e in schema.error_log]}
    check(result["xsd"] == expected["xsd"], "Unexpected schema outcome")
    check((result["xsd"] == "valid") == (expected["parse"] == "accepted"), "Inconsistent oracle")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path,
                        default=os.environ.get("COMPARISON_CACHE", "/workspace/bridge-comparison-cache"))
    parser.add_argument("--fetch", action="store_true", help="Download missing, pinned public inputs")
    args = parser.parse_args()
    cache = args.cache.resolve()
    check(not cache.is_relative_to(ROOT), "Keep third-party inputs outside the repository")
    for directory in ("v1", "inputs", "cases"):
        folder = cache / directory
        check(not folder.is_symlink(), "Refusing a symlinked cache directory")
        folder.mkdir(exist_ok=True, parents=True)
    lock_bytes = (FIXTURES / "sources.lock.json").read_bytes()
    manifest_bytes = (FIXTURES / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    entries = manifest["cases"]
    check([e["id"] for e in entries] == ["01-temperature", *CASE_IDS], "Unexpected fixture list")
    sources = prepare_sources(cache, json.loads(lock_bytes), args.fetch)
    schema = load_schema(sources)
    verify_pair(sources["inputs/ehrbase_multi_occurrence.de.opt"],
                json.loads(sources["inputs/multi_occurrence.json"]), entries[0]["expect"])
    results = []
    files = {}
    for entry in entries:
        case_id = entry["id"]
        check(entry["file"] == case_id + ".opt", "Unexpected fixture name")
        data = (sources["inputs/ehrbase_multi_occurrence.de.opt"] if case_id == "01-temperature"
                else synthetic(case_id))
        check(digest(data) == entry["sha256"], f"Fixture drift in {case_id}")
        result = validate(data, schema, entry["expect"])
        results.append({"id": case_id, "inputSha256": digest(data), **result})
        files[entry["file"]] = data

    cases_dir = cache / "cases"
    check(not {p.name for p in cases_dir.glob("*.opt")} - files.keys(), "Unexpected cached OPT")
    for name, data in files.items():
        path = cases_dir / name
        check(not path.is_symlink(), "Refusing a symlinked case")
        if path.exists():
            check(path.read_bytes() == data, f"Stale fixture {name}. Use a clean cache.")
        else:
            with path.open("xb") as out:
                out.write(data)
    print(json.dumps({
        "fixtureManifestSha256": digest(manifest_bytes),
        "sourcesLockSha256": digest(lock_bytes),
        "lxml": etree.__version__,
        "libxml2": ".".join(map(str, etree.LIBXML_VERSION)),
        "webTemplatePair": "template-id-root-temperature-path-and-unit-checks-passed",
        "cases": results,
    }, indent=2))


if __name__ == "__main__":
    main()
