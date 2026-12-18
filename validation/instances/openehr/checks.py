"""Comparisons confined to the two approved OPTs. No bridge model, mapping or converter imports."""
from copy import deepcopy
from decimal import Decimal
import json


class Mismatch(ValueError):
    """A specific failed constraint, without any input data."""


def check(ok, reason):
    if not ok:
        raise Mismatch(reason)


def interval(node, count, reason):
    # The locked XML uses inclusive integer endpoints and sometimes an unbounded upper limit.
    check(node.findtext("lower_included") == "true" and node.findtext("lower_unbounded") == "false", "bounds")
    check(count >= int(node.findtext("lower")), reason)
    if node.findtext("upper_unbounded") == "false":
        check(node.findtext("upper_included") == "true", "bounds")
        check(count <= int(node.findtext("upper")), reason)


def direct_opt(template, record):
    """Match each sibling set separately, including the siblings within each repeated CLUSTER."""
    check(record["archetype_details"]["template_id"]["value"] == template.findtext("template_id/value"),
          "template-id")

    def node_id(obj):
        return obj.findtext("archetype_id/value") or obj.findtext("node_id") or None

    def visit(obj, data):
        check(obj.findtext("rm_type_name") == data["_type"], "rm-type")
        check(node_id(obj) == data.get("archetype_node_id"), "node-id")
        if obj.find("archetype_id") is not None:
            check(data["archetype_details"]["archetype_id"]["value"] == node_id(obj), "archetype-id")
        for attr in obj.findall("attributes"):
            name = attr.findtext("rm_attribute_name")
            interval(attr.find("existence"), int(name in data), "existence")
            if name not in data:
                continue
            card = attr.find("cardinality")
            values = data[name]
            if card is None:
                check(isinstance(values, dict), "single")
                values = [values]
            else:
                check(isinstance(values, list), "multiple")
                check(card.findtext("is_ordered") == "true" and card.findtext("is_unique") == "false", "collection")
                interval(card.find("interval"), len(values), "cardinality")
            children = attr.findall("children")
            by_id = {node_id(child): [] for child in children}
            check(len(by_id) == len(children), "ambiguous")
            for value in values:
                key = value.get("archetype_node_id")
                check(key in by_id, "unknown-child")
                by_id[key].append(value)
            for child in children:
                matches = by_id[node_id(child)]
                interval(child.find("occurrences"), len(matches), "occurrences")
                for match in matches:
                    visit(child, match)

    root = template.find("definition")
    interval(root.find("occurrences"), 1, "occurrences")
    visit(root, record)


def numeric_policy(node):
    """The fixtures encode scale explicitly. The draft OPTs do not impose this policy."""
    if isinstance(node, list):
        for child in node:
            numeric_policy(child)
    elif isinstance(node, dict):
        if node.get("_type") == "DV_COUNT":
            check(type(node["magnitude"]) is int, "count-type")
        elif node.get("_type") == "DV_QUANTITY":
            magnitude = node["magnitude"]
            check(type(magnitude) in (int, Decimal), "magnitude-type")
            check(type(node["precision"]) is int, "precision-type")
            check(node["precision"] == -Decimal(magnitude).as_tuple().exponent, "precision-scale")
            # Only the synthetic measurement mapping fixes this unit. The OPT has no unit list.
            check(node.get("units") == "cm", "units")
        for child in node.values():
            numeric_policy(child)


def readback(source, actual):
    """Check exact scalar values and array order, allowing only observed SDK normalizations."""
    normalized = deepcopy(source)
    for node in [normalized, *normalized["content"]]:
        details = node["archetype_details"]
        check(details.pop("_type") == "ARCHETYPED", "details-type")
        check(details["archetype_id"].pop("_type") == "ARCHETYPE_ID", "archetype-id-type")
    check(normalized["archetype_details"]["template_id"].pop("_type") == "TEMPLATE_ID", "template-id-type")

    def compare(a, b):
        check(type(a) is type(b), "scalar-type")
        if isinstance(a, dict):
            check(a.keys() == b.keys(), "keys")
            return sum(compare(a[k], b[k]) for k in a)
        if isinstance(a, list):
            check(len(a) == len(b), "length")
            return sum(compare(x, y) for x, y in zip(a, b, strict=True))
        check(a == b, "scalar-value")
        return int(isinstance(a, Decimal) and not a.same_quantum(b))

    return compare(normalized, actual)


def clean(sample):
    return (sample["rmViolations"] == sample["templateViolations"] == 0
            and sample["directOpt"] == sample["numericPolicy"] == sample["readback"] == "matched")


def results(template, raw, sample):
    original = json.loads(raw, parse_float=Decimal)
    actual = json.loads(sample.pop("readback"), parse_float=Decimal)
    for name, fn in (("directOpt", lambda: direct_opt(template, original)),
                     ("numericPolicy", lambda: numeric_policy(original)),
                     ("readback", lambda: readback(original, actual))):
        try:
            changes = fn()
        except Mismatch as failure:
            sample[name] = str(failure)
        else:
            sample[name] = "matched"
            if name == "readback":
                sample["decimalScaleChanges"] = changes
    return sample
