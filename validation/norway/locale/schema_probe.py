"""Check invented OET strings and OPT magnitudes against the pinned XSDs offline."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from lxml import etree


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OET = '''<template xmlns="openEHR/v1/Template" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <id>urn:example:probe</id><name>Probe</name>
  <definition xsi:type="EVALUATION" archetype_id="openEHR-EHR-EVALUATION.probe.v0">
    <Rule path="/data[at0001]/items[at0002]" default="{token} 1">
      <constraint xsi:type="multipleConstraint"><includedTypes>Quantity</includedTypes></constraint>
    </Rule>
  </definition>
</template>'''
OCCURRENCES = '''<occurrences><lower_unbounded>false</lower_unbounded><upper_unbounded>false</upper_unbounded>
  <lower>1</lower><upper>1</upper></occurrences>'''
OPT = '''<template xmlns="http://schemas.openehr.org/v1" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <language><terminology_id><value>ISO_639-1</value></terminology_id><code_string>{lang}</code_string></language>
  <template_id><value>urn:example:probe</value></template_id><concept>Probe</concept>
  <definition><rm_type_name>EVALUATION</rm_type_name>{occ}<node_id>at0000</node_id>
    <archetype_id><value>openEHR-EHR-EVALUATION.probe.v0</value></archetype_id>
  </definition>
  <constraints><attributes>
    <rm_attribute_name>value</rm_attribute_name>
    <children><rm_type_name>DV_QUANTITY</rm_type_name>{occ}<node_id/>
      <default_value xsi:type="DV_QUANTITY"><magnitude>{token}</magnitude><units>1</units></default_value>
    </children>
    <differential_path>/data[at0001]/items[at0002]</differential_path>
  </attributes></constraints>
</template>'''


def controls():
    for token, numeric in [('7.3', True), ('7,3', False), ('73', True), ('abc', False)]:
        yield 'oet', OET.format(token=token), True
        for lang in ('nb', 'en'):
            yield 'opt', OPT.format(token=token, lang=lang, occ=OCCURRENCES), numeric


def stage_schemas(folder):
    # Use the offline plan only. Both validators see the same verified snapshots.
    api = runpy.run_path(str(ROOT / 'scripts/prepare-xml-cache.py'))
    cache = Path(os.environ['COMPARISON_CACHE'])
    if not cache.is_absolute() or cache.resolve().is_relative_to(ROOT):
        raise ValueError('external cache required')
    sources = {name: api['REVIEW']['verified'](cache, name, digest)
               for name, (_, digest) in api['plan']('formats').items()}
    for name, data in sources.items():
        (folder / Path(name).name).write_bytes(data)
    return sources


def check(folder):
    sources = stage_schemas(folder)
    load_opt = runpy.run_path(str(ROOT / 'scripts/comparison-fixtures.py'))['load_schema']
    parser = etree.XMLParser(no_network=True, load_dtd=False, resolve_entities=False)
    schemas = {'oet': etree.XMLSchema(etree.fromstring(sources['CompositionTemplate-1.0.1.xsd'], parser)),
               'opt': load_opt(sources)}
    command = ['java', '-Duser.language=en', str(HERE / 'SchemaProbe.java')]
    expected = []
    for kind, xml, valid in controls():
        schema = schemas[kind]
        if schema.validate(etree.fromstring(xml, parser)) != valid:
            raise SystemExit(f'Unexpected lxml result for synthetic {kind} control')
        if not valid:
            error, = schema.error_log
            if 'magnitude' not in error.message or 'double' not in error.message:
                raise SystemExit('Unexpected lxml rejection reason')
        command.extend((kind, xml))
        expected.append('valid' if valid else 'invalid-double')
    env = dict(PATH=os.environ['PATH'], LANG='C.UTF-8', HOME=str(folder), TMPDIR=str(folder))
    probe = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, timeout=60)
    if probe.returncode or probe.stdout.splitlines() != expected:
        raise SystemExit('Unexpected JAXP result for synthetic schema controls')
    print(f'lxml and JAXP verified {len(expected)} synthetic controls, including '
          f'{expected.count("invalid-double")} rejected OPT magnitudes.')


if __name__ == '__main__':
    try:
        with tempfile.TemporaryDirectory() as tmp:
            check(Path(tmp))
    except (KeyError, OSError, ValueError, etree.LxmlError, subprocess.SubprocessError):
        raise SystemExit('Check the six pinned schemas in COMPARISON_CACHE and JDK 21.') from None
