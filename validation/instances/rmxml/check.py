#!/usr/bin/env python3
"""Validate the two canonical XML examples offline or fetch the pinned composition schemas."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
from unittest.mock import patch

from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SDK = runpy.run_path(str(HERE.parent / "openehr/validate.py"))
XML = runpy.run_path(str(HERE / "adapter.py"))
to_xml, from_xml = XML["to_xml"], XML["from_xml"]
load, dump = XML["JSON"]["load"], XML["JSON"]["dump"]


def mutations(raw):
    yield "doctype", b"<!DOCTYPE composition>" + raw
    dtd = b'<!DOCTYPE composition [<!ENTITY probe SYSTEM "urn:synthetic-inert">]>'
    yield "external entity", dtd + raw.replace(b"Indoor measurement", b"&probe;")
    yield "processing instruction", b"<?example synthetic?>" + raw
    yield "encoding", b'<?xml version="1.0" encoding="UTF-16"?>' + raw
    yield "oversized", raw + b" " * XML["LIMIT"]
    yield "utf-16", raw.decode().encode("utf-16")
    yield "truncated", raw[:-6]
    yield "depth", raw.replace(b"Indoor measurement", b"<value>" * 17 + b"</value>" * 17)
    yield "element count", raw.replace(b"</data>", b"<items/>" * 4096 + b"</data>")
    for name, old, new in (
        ("namespace", b"http://schemas.openehr.org/v1", b"urn:wrong"),
        ("external hint", b"<composition ", b'<composition xsi:schemaLocation="urn:example urn:inert" '),
        ("unknown field", b"</context>", b"<unknown/></context>"),
        ("known extra field", b"<setting>", b"<location>Example</location><setting>"),
        ("duplicate", b"</precision>", b"</precision><precision>2</precision>"),
        ("type", b'DV_QUANTITY', b'UNKNOWN'),
        ("template", b"bridge-draft-8bfaf4238cd722a5.v0", b"other.v0"),
        ("unknown attribute", b"<composition ", b'<composition unknown="1" '),
        ("unit", b"<units>cm", b"<units>kg"),
        ("scale", b"171.20", b"171.2"),
        ("extra digits", b"171.20", b"171.20000000000000001"),
        ("quantity syntax", b"171.20", b"1.7120e2"),
        ("zero height", b"171.20", b"0.00"),
        ("missing precision", b"<precision>2</precision>", b""),
        ("count type", b"<magnitude>0", b"<magnitude>1.25"),
    ):
        if old not in raw:
            raise SystemExit("Unexpected synthetic fixture")
        yield name, raw.replace(old, new, 1)


def controls(jars, cache, xml, original, schema):
    def refused(name, operation, payload):
        try:
            operation(jars, payload, cache)
        except ValueError:
            return
        raise SystemExit("Unexpected acceptance for " + name)

    invalid = dict(mutations(xml))
    # Exercise the published XSD separately from the narrower adapter contract.
    for name in ("known extra field", "template", "unit", "scale", "extra digits", "quantity syntax",
                 "zero height", "missing precision", "duplicate", "count type"):
        allowed = name not in ("duplicate", "count type")
        if schema.validate(XML["parse"](invalid[name])) != allowed:
            raise SystemExit("Unexpected composition XSD control outcome")
    # Confirm that the guard rejects these before invoking any Java parser.
    with patch.dict(XML["convert"].__globals__, sdk=raise_unexpected_sdk):
        for name, payload in invalid.items():
            refused(name, from_xml, payload)
        refused("unrecognised JSON class", to_xml, original.replace(b'"DV_TEXT"', b'"OTHER"', 1))
        refused("extra JSON property", to_xml, original.replace(b"{", b'{"unknown": false,', 1))

    # Change only the second note in the first reading. Verify escaping, position and UTC spelling.
    edited = xml.replace(b">Synthetic record<", ">Note Æ &amp; &lt;x&gt;<".encode()).replace(b"+01:00", b"+00:00")
    expected = load(original)
    expected["content"][0]["data"]["items"][0]["items"][3]["value"]["value"] = "Note Æ & <x>"
    expected["context"]["start_time"]["value"] = "2026-12-18T10:00:00+00:00"
    if from_xml(jars, edited, cache) != dump(expected):
        raise SystemExit("Edited XML readback mismatch")
    with patch.dict(XML["convert"].__globals__, sdk=lambda *_: expected):
        refused("changed SDK readback", from_xml, xml)
    return len(invalid) + 3


def raise_unexpected_sdk(*_):
    raise SystemExit("Untrusted mutation reached the SDK")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=os.environ.get("COMPARISON_CACHE", ROOT.parent / "bridge-comparison-cache"))
    cli.add_argument("--fetch-only", action="store_true")
    args = cli.parse_args()
    cache = args.cache.resolve()
    schema = XML["prepare"](cache, args.fetch_only)
    if args.fetch_only:
        print("Verified pinned composition schemas.")
        return
    jars = SDK["classpath"](cache, False)
    for name, (_, _, pin) in SDK["FIXTURES"].items():
        folder = ROOT / "examples/data" / name
        original = SDK["snapshot"](folder / "composition.json", 65536)
        xml = SDK["snapshot"](folder / "composition.xml", XML["LIMIT"])
        if sha256(original).hexdigest() != pin or to_xml(jars, original, cache) != xml:
            raise SystemExit("Unexpected canonical XML fixture")
        if from_xml(jars, xml, cache) != dump(load(original)):
            raise SystemExit("Canonical JSON mismatch")
        if name == "measurements":
            count = controls(jars, cache, xml, original, schema)
    print(f"Verified both composition XML pairs, one edited record and {count} refusal controls.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, etree.LxmlError, subprocess.SubprocessError):
        raise SystemExit("Composition XML checks failed. Verify the fixtures and approved cache.") from None
