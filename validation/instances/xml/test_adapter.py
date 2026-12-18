"""Synthetic tests for the R4 response wire boundary. See validate.py for independent readback."""
import json
from pathlib import Path
import random
import runpy
import unittest

ADAPTER = runpy.run_path(str(Path(__file__).with_name("adapter.py")))
from_xml, to_xml = ADAPTER["from_xml"], ADAPTER["to_xml"]
ELEMENTS, LIMIT = ADAPTER["ELEMENTS"], ADAPTER["LIMIT"]
BASE = Path(__file__).resolve().parents[3] / "examples/data"
SOURCE = (BASE / "measurements/response.json").read_bytes()
XML = (BASE / "measurements/response.xml").read_bytes()
BODY = XML.split(b"\n", 1)[1]


def changed(data, old, new):
    assert old in data
    return data.replace(old, new, 1)


class Wire(unittest.TestCase):
    def refused(self, convert, data):
        with self.assertRaisesRegex(ValueError, "^QR_WIRE_REFUSED$"):
            convert(data)

    def test_fixtures_and_exact_numbers(self):
        for case in ("measurements", "medicines"):
            data = (BASE / case / "response.json").read_bytes()
            xml = (BASE / case / "response.xml").read_bytes()
            self.assertEqual(xml, to_xml(data))
            returned = from_xml(xml)
            self.assertEqual(xml, to_xml(returned))
            self.assertEqual(json.loads(data, parse_float=str), json.loads(returned, parse_float=str))
        self.assertIn(b'"value":171.20,', from_xml(XML))
        self.assertIn(b'"valueInteger":0}', from_xml(XML))
        self.assertIn(b'"valueBoolean":false}', returned)

    def test_xml_prefixes_and_json_key_order(self):
        self.assertEqual(from_xml(XML), from_xml(BODY))
        prefixed = changed(BODY, b'<subject>', b'<f:subject xmlns:f="http://hl7.org/fhir">')
        self.assertEqual(from_xml(XML), from_xml(changed(prefixed, b'</subject>', b'</f:subject>')))
        data = changed(SOURCE, b'"value": 171.20,\n                "unit": "cm"',
                      b'"unit": "cm", "value": 171.20')
        self.assertEqual(to_xml(data), XML)

    def test_optional_text_unicode_and_escaping(self):
        data = json.loads((BASE / "medicines/response.json").read_bytes())
        item = data["item"][0]
        item["text"] = "Current medicines"
        item["item"][1]["item"][0]["answer"][0]["valueString"] = 'Å & <test> "x"\t\r\n🧪 value=\''
        xml = to_xml(json.dumps(data).encode())
        self.assertIn(b'&amp; &lt;test&gt; &quot;x&quot;&#9;&#13;&#10;', xml)
        self.assertEqual(json.loads(from_xml(xml)), data)
        self.refused(from_xml, xml.replace(b'&#10;', b'\n'))
        rng = random.Random(41)
        tokens = ["value='", 'value="', "Å", "\t", "\r", "\n", "<!DOCTYPE", "<?xml", "&x;", "🧪", "<", ">", "&"]
        for _ in range(1000):
            value = "test" + "".join(rng.choices(tokens, k=rng.randrange(1, 32)))
            item["item"][1]["item"][0]["answer"][0]["valueString"] = value
            self.assertEqual(json.loads(from_xml(to_xml(json.dumps(data).encode()))), data)

    def test_numeric_boundaries(self):
        for n in (b"0", b"0.0000", b"-0.0001", b"12345678.9010", b"999999999999"):
            data = changed(SOURCE, b"171.20", n)
            self.assertIn(b'"value":' + n + b',', from_xml(to_xml(data)))
        for n in (b"-2147483648", b"2147483647"):
            data = changed(SOURCE, b'"valueInteger": 0', b'"valueInteger": ' + n)
            self.assertIn(b'"valueInteger":' + n + b'}', from_xml(to_xml(data)))

    def test_unsafe_numbers(self):
        for n in (b"NaN", b"Infinity", b"-Infinity", b"-0", b"-0.000", b"+1", b"1e3", b"1E-2", b"1.",
                  b"00", b"4.00000", b"1000000000000", b"123456789.1234", b"true", b"null", b'"1"'):
            self.refused(to_xml, changed(SOURCE, b"171.20", n))
            self.refused(from_xml, changed(XML, b"171.20", n))
        for n in (b"-0", b"false", b"1.0", b"1e0", b"2147483648", b"-2147483649", b'"0"', b"null"):
            self.refused(to_xml, changed(SOURCE, b'"valueInteger": 0', b'"valueInteger": ' + n))
            self.refused(from_xml, changed(XML, b'value="0"', b'value="' + n + b'"'))

    def test_exact_boolean(self):
        data = (BASE / "medicines/response.json").read_bytes()
        xml = to_xml(data)
        for bad in (b"False", b"FALSE", b"0", b"null", b'"false"'):
            self.refused(to_xml, changed(data, b"false", bad))
            self.refused(from_xml, changed(xml, b"false", bad))

    def test_wrong_resource_and_unsupported_json(self):
        for old, new in (
            (b"QuestionnaireResponse", b"Questionnaire"),
            (b'"value": 171.20', b'"value": 171.20,"value": 171.20'),
            (b'"status"', b'"id":"x","status"'),
            (b'"completed"', b'"in-progress"'),
            (b'"item": [', b'"extension": ['),
            (b'"item": [', b'"item": [], "other": ['),
            (b'"linkId"', b'"answer":[{"valueInteger":1}], "linkId"'),
            (b'"answer": [', b'"answer": {"valueInteger":0}, "other": ['),
            (b'"valueQuantity": {', b'"valueQuantity": {"comparator": "<",'),
            (b'"valueString":', b'"valueString": null, "_valueString":'),
            (b'"valueInteger":', b'"valueString": "other", "valueInteger":'),
            (b'"valueInteger":', b'"valueDecimal":'),
            (b'"unit": "cm"', b'"unit": "m"'),
            (b'http://unitsofmeasure.org', b'http://example.test'),
            (b'"Indoor measurement"', b'""'),
            (b'"Indoor measurement"', b'23'),
            (b'"Indoor measurement"', b'"\\ud800"'),
            (b'"Indoor measurement"', b'"\\u0001"'),
        ):
            self.refused(to_xml, changed(SOURCE, old, new))
        for payload in (b'[]', b'{}', b'null', SOURCE + b'{}', b'\xff', b'[' * 2000 + b']' * 2000):
            self.refused(to_xml, payload)
        for invalid in ([], {}, None, [None], [{"linkId": "missing"}],
                        [{"linkId": "empty", "answer": []}], [{"linkId": "empty", "item": []}],
                        [{"linkId": "shape", "answer": {"valueInteger": 0}}]):
            payload = {**json.loads(SOURCE), "item": invalid}
            self.refused(to_xml, json.dumps(payload).encode())

    def test_unknown_content_namespace_attributes_order_and_cardinality(self):
        for old, new in (
            (b'http://hl7.org/fhir', b'https://hl7.org/fhir'),
            (b'<subject>', b'<subject xmlns="">'),
            (b'<subject>', b'<subject id="x">'),
            (b'<subject>', b'<subject>text'),
            (b'</subject>', b'</subject>text'),
            (b'<subject>', b'<extension url="x"/><subject>'),
            (b'<subject>', b'<modifierExtension url="x"/><subject>'),
            (b'<item>', b'<item id="x">'),
            (b'<answer>', b'<answer><valueBoolean value="false"/>'),
            (b'<answer>', b'<answer><item><linkId value="y"/></item>'),
            (b'<valueQuantity>', b'<valueQuantity><comparator value="&lt;"/>'),
            (b'<valueInteger value="0"/>', b'<valueInteger>0</valueInteger>'),
            (b'<valueInteger value="0"/>', b'<valueInteger value="0"><extension/></valueInteger>'),
            (b'<valueInteger value="0"/>', b'<valueInteger value="0" id="x"/>'),
            (b'<status value="completed"/>', b''),
            (b'<status value="completed"/>', b'<status value="completed"/><status value="completed"/>'),
            (b'<unit value="cm"/>', b'<unit value="m"/>'),
            (b'<unit value="cm"/>', b'<code value="cm"/>'),
            (b'<value value="171.20"/>\n          <unit value="cm"/>', b'<unit value="cm"/><value value="171.20"/>'),
        ):
            self.refused(from_xml, changed(XML, old, new))

    def test_entities_inclusions_comments_and_wrong_encoding(self):
        for prefix in (b'<!DOCTYPE QuestionnaireResponse SYSTEM "file:///nonexistent">',
                       b'<!DOCTYPE QuestionnaireResponse [<!ENTITY x "marker">]>',
                       b'<!DOCTYPE QuestionnaireResponse [<!ENTITY x SYSTEM "https://example.invalid">]>',
                       b'<?xml-stylesheet href="file:///none"?>', b'<!--comment-->',
                       b'<?xml version="1.0" encoding="ISO-8859-1"?>', b'<?xml version="1.1"?>'):
            self.refused(from_xml, prefix + BODY)
        with_entity = changed(BODY, b"Indoor measurement", b"&x;")
        self.refused(from_xml, b'<!DOCTYPE QuestionnaireResponse [<!ENTITY x "marker">]>' + with_entity)
        self.refused(from_xml, b'<!DOCTYPE QuestionnaireResponse [<!ENTITY x SYSTEM "file:///none">]>' + with_entity)
        for payload in (b'\0' + XML, BODY.decode().encode('utf-16'), XML + b'<?after x?>', XML + XML,
                        changed(XML, b'<subject>', b'<![CDATA[x]]><subject>'),
                        changed(XML, b'171.20', b'&undeclared;'),
                        changed(XML, b'<subject>', b'<include xmlns="http://www.w3.org/2001/XInclude"'
                                b' href="file:///none"/><subject>')):
            self.refused(from_xml, payload)

    def test_limits(self):
        for convert, source in ((to_xml, SOURCE), (from_xml, XML)):
            self.refused(convert, b"")
            self.refused(convert, source + b" " * LIMIT)
            self.refused(convert, changed(source, b"Indoor measurement", b'x' * 65537))
        obj = json.loads(SOURCE)
        row = obj['item'][0]['item'][1]
        obj['item'] = [row]
        row['answer'] *= (ELEMENTS - 8) // 2  # Six header elements plus item and linkId.
        boundary = to_xml(json.dumps(obj).encode())
        self.assertEqual(to_xml(from_xml(boundary)), boundary)
        row['answer'].append({"valueInteger": 1})
        self.refused(to_xml, json.dumps(obj).encode())
        answer = b'<answer><valueString value="test"/></answer>'
        self.refused(from_xml, changed(BODY, b'<answer>', answer * (ELEMENTS // 2) + b'<answer>'))
        obj['item'] = [{"linkId": "x", "answer": [{"valueInteger": 1}]}]
        for _ in range(20):
            obj['item'] = [{"linkId": "y", "item": obj['item']}]
        self.refused(to_xml, json.dumps(obj).encode())
        wrapped = changed(BODY, b'<item>', b'<item><linkId value="group"/>' * 20 + b'<item>')
        wrapped = changed(wrapped, b'</QuestionnaireResponse>', b'</item>' * 20 + b'</QuestionnaireResponse>')
        self.refused(from_xml, wrapped)
        # An input under 1 MiB can exceed the output limit after XML escaping.
        row = {"linkId": "x", "answer": [{"valueString": "&" * 65536}] * 4}
        obj["item"] = [row]
        self.refused(to_xml, json.dumps(obj).encode())
        # Backslashes need JSON escaping, so the reverse direction can grow too.
        answer = b'<answer><valueString value="' + b'\\' * 65536 + b'"/></answer>'
        self.refused(from_xml, changed(BODY, b'<answer>', answer * 8 + b'<answer>'))


if __name__ == "__main__":
    unittest.main()
