"""Static SDC review of an R4 Questionnaire already accepted by FhirR4Importer.

Walk the same source bytes. Never resolve references, execute logic, or relax
the importer's storage exclusions. Only emit known names and structural facts.
"""
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

R4 = "4.0.1"
RELEASES = ("3.0.0", "4.0.0")
INDEX_SHA256 = "14a3d76f2ca1fbdf1e91f63747301a22af1f64d426776c671a045a4259c6f710"


def _inventory():
    data = Path(__file__).with_name("inventory.json").read_bytes()
    if sha256(data).hexdigest() != INDEX_SHA256:
        raise ValueError("unexpected-sdc-inventory")
    return json.loads(data)


INDEX = _inventory()
CORE = "http://hl7.org/fhir/StructureDefinition/"
TRANSLATION = CORE + "translation"
SDC = "http://hl7.org/fhir/uv/sdc/StructureDefinition/"
ITEM = "Questionnaire.item"
QUESTIONNAIRE = "Questionnaire"
EXPRESSIONS = ("text/fhirpath", "text/cql", "text/cql-expression", "text/cql-identifier",
               "application/x-fhir-query")
# Only these names can appear in output pointers. Unknown subtrees are still scanned.
FIELDS = frozenset("""
    item extension modifierExtension meta profile contained code system version display
    title text prefix description purpose status language name type linkId url definition
    answerOption answerValueSet initial initialSelected enableWhen enableBehavior answerCoding
    required readOnly repeats maxLength identifier useContext jurisdiction subjectType
    coding tag security reference expression value
""".split())
STRINGS = frozenset("""
    valueBase64Binary valueCanonical valueCode valueDate valueDateTime valueId valueInstant
    valueMarkdown valueOid valueString valueTime valueUri valueUrl valueUuid
""".split())
INTEGERS = {"valueInteger": -(2**31), "valuePositiveInt": 1, "valueUnsignedInt": 0}
CHOICES = frozenset(INDEX[R4]["valueChoices"])
POINTER_FIELDS = FIELDS | CHOICES
BEHAVIOUR = ("enableWhen", "enableBehavior", "required", "repeats", "readOnly",
             "initial", "answerOption", "maxLength")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _language(tag):
    return tag.lower() if isinstance(tag, str) and tag.lower() in ("nb", "nn", "en") else "other"


def _pointer(base, name):
    if base is None or (isinstance(name, str) and name.removeprefix("_") not in POINTER_FIELDS):
        return None
    return f"{base}/{name}"


def _context(parent, name):
    if name == "item" and parent in (QUESTIONNAIRE, ITEM):
        return ITEM
    if parent == ITEM and name in ("code", "answerOption", "enableWhen", "initial"):
        return ITEM + "." + name
    if name in ("valueCoding", "answerCoding", "coding") or (parent == QUESTIONNAIRE and name == "code"):
        return "Coding"
    if name in ("_title", "_text", "_prefix", "_display", "_valueString"):
        return "string"
    if name in ("_description", "_purpose", "_valueMarkdown"):
        return "markdown"
    if name in ("_code", "_language", "_status", "_valueCode"):
        return "code"
    return "other"


def _matches(context, allowed):
    if context == "other" or (context == QUESTIONNAIRE and "Element" in allowed):
        return None
    return (context in allowed or ("Resource" in allowed and context == QUESTIONNAIRE)
            or ("Element" in allowed and context != QUESTIONNAIRE)
            or ("Coding" in allowed and context == ITEM + ".code"))


def _shape(name, value):
    if name in STRINGS:
        return _text(value)
    if name == "valueBoolean":
        return type(value) is bool
    if name in INTEGERS:
        return type(value) is int and INTEGERS[name] <= value < 2**31
    if name == "valueDecimal":
        return type(value) in (int, Decimal)
    return name in CHOICES and isinstance(value, dict) and bool(value)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _invalid(_):
    raise ValueError


def read(data: bytes, release: str) -> dict:
    """Explicit guide selection. Compatibility findings stay in the review report."""
    if release not in RELEASES:
        raise ValueError("unsupported-sdc-release")
    if not isinstance(data, bytes) or len(data) > 256 * 1024:
        raise ValueError("invalid-questionnaire")
    try:
        source = json.loads(data.decode("utf-8"), object_pairs_hook=_unique,
                            parse_float=Decimal, parse_constant=_invalid)
    except (ValueError, ArithmeticError, RecursionError):
        raise ValueError("invalid-questionnaire") from None
    if not isinstance(source, dict) or source.get("resourceType") != QUESTIONNAIRE:
        raise ValueError("invalid-questionnaire")
    inspection = _Inspection(data, release, source)
    inspection.walk(source, "", QUESTIONNAIRE)
    if len(json.dumps(inspection.report)) > 1024 * 1024:
        raise ValueError("sdc-report-limit")
    return inspection.report


class _Inspection:
    def __init__(self, data, release, source):
        self.release = release
        self.other = next(v for v in RELEASES if v != release)
        self.report = {
            "sourceSha256": sha256(data).hexdigest(), "fhirVersion": R4, "sdcVersion": release,
            "packageSha256": INDEX[release]["sha256"], "corePackageSha256": INDEX[R4]["sha256"],
            "inventorySha256": INDEX_SHA256,
            "language": _language(source.get("language")),
            "reviewRequired": True, "clinicalApproval": False, "igConformance": "not-assessed",
            "execution": "disabled", "terminologyValidation": "not-performed",
            "profiles": [], "extensions": [], "expressions": [], "translations": [],
            "terminology": [], "behaviour": [], "definitions": [], "issues": [],
        }
        meta = source.get("meta")
        if isinstance(meta, dict) and "profile" in meta:
            if not isinstance(meta["profile"], list):
                raise ValueError("invalid-questionnaire")
            for i, profile in enumerate(meta["profile"]):
                self.profile(profile, f"/meta/profile/{i}")
        if "language" not in source:
            self.report["language"] = "unspecified"
        elif self.report["language"] == "other":
            self.issue("/language", "LANGUAGE_UNREVIEWED")
        if "contained" in source:
            self.issue("/contained", "CONTAINED_UNRESOLVED")

    def issue(self, path, code):
        self.report["issues"].append({"pointer": path, "code": code})

    def profile(self, canonical, path):
        if not _text(canonical):
            raise ValueError("invalid-questionnaire")
        url, separator, version = canonical.partition("|")
        row = {"pointer": path, "versionDeclared": bool(separator)}
        self.report["profiles"].append(row)
        if url in INDEX[R4]["profiles"]:
            expected = R4
        elif any(url in INDEX[v]["profiles"] for v in RELEASES):
            expected = self.release
        else:
            self.issue(path, "UNKNOWN_PROFILE")
            return
        row["url"] = url
        if url not in INDEX[expected]["profiles"]:
            self.issue(path, "PROFILE_OUTSIDE_RELEASE")
        if separator and version != expected:
            self.issue(path, "PROFILE_VERSION_CONFLICT")
        if not separator and expected != R4:
            self.issue(path, "SDC_PROFILE_UNVERSIONED")

    def walk(self, node, path, context, depth=1, parts=None):
        if depth > 48:
            raise ValueError("sdc-depth-limit")
        if isinstance(node, list):
            for i, child in enumerate(node):
                self.walk(child, _pointer(path, i), context, depth + 1)
            return
        if not isinstance(node, dict):
            return
        if context == ITEM:
            fields = [key for key in BEHAVIOUR if key in node]
            if fields:
                self.report["behaviour"].append({"pointer": path, "fields": fields})
            if "definition" in node:
                self.report["definitions"].append(_pointer(path, "definition"))
            if "answerValueSet" in node:
                ref = node["answerValueSet"]
                self.report["terminology"].append({
                    "pointer": _pointer(path, "answerValueSet"), "role": "answerValueSet",
                    "versionPresent": _text(ref) and bool(ref.partition("|")[2])})
        if context in (ITEM + ".code", "Coding"):
            row = {"pointer": path, "role": context,
                   "fields": [k for k in ("system", "version", "code", "display") if _text(node.get(k))]}
            self.report["terminology"].append(row)
            if not all(k in row["fields"] for k in ("system", "code")):
                self.issue(path, "INCOMPLETE_CODING")
        for key, value in node.items():
            target = _pointer(path, key)
            if key in ("extension", "modifierExtension"):
                self.extensions(value, target, context, node, key == "modifierExtension", parts, depth)
                continue
            if key == "valueExpression":
                self.expression(value, target)
            if isinstance(value, (dict, list)):
                self.walk(value, target, _context(context, key), depth + 1)

    def expression(self, value, path):
        obj = value if isinstance(value, dict) else {}
        language = obj.get("language")
        row = {"pointer": path, "language": language if language in EXPRESSIONS else "other",
               "inline": _text(obj.get("expression")), "reference": _text(obj.get("reference")),
               "executable": False}
        self.report["expressions"].append(row)
        if path is None:
            self.issue(path, "UNLOCATED_EXPRESSION")
        if not _text(language) or not (row["inline"] or row["reference"]):
            self.issue(path, "EXPRESSION_INCOMPLETE")
        if row["language"] == "other":
            self.issue(path, "EXPRESSION_LANGUAGE_UNREVIEWED")

    def extensions(self, values, base, context, owner, modifier, parts, depth):
        if not isinstance(values, list) or not values:
            raise ValueError("invalid-extension-array")
        seen = Counter()
        languages = set()
        for i, ext in enumerate(values):
            if len(self.report["extensions"]) >= 1024:
                raise ValueError("sdc-extension-limit")
            path = _pointer(base, i)
            if not isinstance(ext, dict) or not _text(ext.get("url")):
                raise ValueError("invalid-extension")
            url = ext["url"]
            seen[url] += 1
            row = {"pointer": path, "context": context, "modifier": modifier}
            self.report["extensions"].append(row)
            if path is None:
                self.issue(None, "UNLOCATED_EXTENSION")
            if modifier:
                self.issue(path, "MODIFIER_REVIEW")
            spec = self.identify(url, row, parts, path)
            if spec:
                if spec["max"] == "1" and seen[url] > 1:
                    self.issue(path, "EXTENSION_REPEATED")
                if "contexts" in spec:
                    matches = _matches(context, spec["contexts"])
                    if matches is None:
                        self.issue(path, "CONTEXT_UNVERIFIED")
                    elif not matches:
                        self.issue(path, "CONTEXT_CONFLICT")
                    if modifier != spec.get("modifier", False):
                        self.issue(path, "MODIFIER_CONFLICT")
                if url == TRANSLATION:
                    self.translation(ext, path, languages)
                if url == SDC + "sdc-rendering-criticalExtension":
                    self.issue(path, "CRITICAL_RENDERING_UNSUPPORTED")
                if context == ITEM:
                    self.conflicts(url, owner, path)
            self.shape(ext, path, spec, row)
            self.walk(ext, path, "Extension", depth + 2, spec.get("parts") if spec else None)
        if parts:
            for name, spec in parts.items():
                if seen[name] < spec["min"]:
                    self.issue(base, "REQUIRED_PART_MISSING")

    def identify(self, url, row, parts, path):
        if parts and url in parts:
            row["part"] = url
            return parts[url]
        for version in (R4, self.release, self.other):
            spec = INDEX[version]["extensions"].get(url)
            if spec:
                row.update(url=url, definitionVersion=version, status=spec["status"])
                if version == self.other:
                    self.issue(path, "EXTENSION_OUTSIDE_RELEASE")
                elif spec["status"] == "retired":
                    self.issue(path, "RETIRED_EXTENSION")
                return spec
        self.issue(path, "UNKNOWN_EXTENSION")
        return None

    def shape(self, ext, path, spec, row):
        values = [key for key in ext if key.startswith("value")]
        if any(key not in ("id", "url", "extension") and key.removeprefix("_") not in CHOICES for key in ext):
            self.issue(path, "UNREVIEWED_EXTENSION_FIELD")
        if (len(values) + int("extension" in ext)) != 1:
            self.issue(path, "EXTENSION_SHAPE")
            return
        if values:
            key = values[0]
            row["valueType"] = key if key in CHOICES else "other"
            if not _shape(key, ext[key]):
                self.issue(path, "INVALID_EXTENSION_VALUE")
            if spec and key not in spec["values"]:
                self.issue(path, "VALUE_TYPE_CONFLICT")
        elif spec and "parts" not in spec:
            self.issue(path, "UNEXPECTED_COMPLEX_EXTENSION")

    def translation(self, ext, path, languages):
        children = ext.get("extension")
        if not isinstance(children, list):
            return
        tags = [child.get("valueCode") for child in children
                if isinstance(child, dict) and child.get("url") == "lang"]
        tag = tags[0] if len(tags) == 1 else None
        self.report["translations"].append({"pointer": path, "language": _language(tag)})
        if _language(tag) == "other":
            self.issue(path, "TRANSLATION_LANGUAGE_UNREVIEWED")
        if _text(tag):
            if tag.lower() in languages:
                self.issue(path, "DUPLICATE_TRANSLATION_LANGUAGE")
            languages.add(tag.lower())

    def conflicts(self, url, item, path):
        # Simple item-type restrictions from the published contextInvariant entries.
        types = {
            "choiceColumn": ("choice", "open-choice", "reference"),
            "lookupQuestionnaire": ("reference",),
            "maxQuantity": ("quantity",),
            "minQuantity": ("quantity",),
            "openLabel": ("open-choice",),
            "subQuestionnaire": ("display",),
        }
        if self.release == "3.0.0":
            types["answerOptionsToggleExpression"] = ("choice", "open-choice")
        for name, allowed in types.items():
            if url == SDC + "sdc-questionnaire-" + name and item.get("type") not in allowed:
                self.issue(path, "ITEM_TYPE_CONFLICT")
        incompatible = {
            "calculatedExpression": ("initial",),
            "initialExpression": ("initial",),
            "enableWhenExpression": ("enableWhen",),
            "answerExpression": ("answerOption", "answerValueSet"),
        }
        for name, fields in incompatible.items():
            if url == SDC + "sdc-questionnaire-" + name and any(field in item for field in fields):
                self.issue(path, "BEHAVIOUR_CONFLICT")
