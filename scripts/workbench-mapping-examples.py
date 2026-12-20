#!/usr/bin/env python3
"""Reproduce synthetic workbench packages from the two existing ClinicalData agreements."""
import argparse
import hashlib
import json
from pathlib import Path


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'
OUTPUT = EXAMPLES / 'workbench-mapping'
DIRECTIONS = ['forward', 'reverse']
PAIRS = {
    'measurements': ('data/measurements/questionnaire.json', 'data/measurements/model.json'),
    'medicines': ('reverse/inputs/medication-intake.json', 'reverse/generated-intake.json'),
}


def document(documents, name, raw, media_type='application/json'):
    lock = {'id': name, 'sha256': hashlib.sha256(raw).hexdigest()}
    documents.append({**lock, 'mediaType': media_type, 'content': raw.decode('utf-8')})
    return lock


def add_pair(name, suffix, documents, models, pairs):
    folder = EXAMPLES / 'data' / name
    questionnaire, envelope = [(EXAMPLES / path).read_bytes() for path in PAIRS[name]]
    raw = (folder / 'mapping.json').read_bytes()
    agreement = json.loads(raw)
    q = json.loads(questionnaire)
    opt = json.loads(envelope)['opt']
    tp_alias, q_alias = 'tp' + suffix, 'q' + suffix
    template_ref = document(documents, tp_alias, opt['xml'].encode('utf-8'), 'application/xml')
    model_ref = document(documents, 'model' + suffix, envelope)
    q_ref = document(documents, q_alias, questionnaire)
    mapping_ref = document(documents, 'agreement' + suffix, raw)
    if (template_ref['sha256'] != agreement['optSha256'] or q_ref['sha256'] != agreement['questionnaireSha256']
            or opt['templateId'] != agreement['templateId'] or q['resourceType'] != 'Questionnaire'
            or q['url'] + '|' + q['version'] != agreement['questionnaire']
            or agreement['status'] != 'test-only' or agreement['approval'] != 'unapproved'):
        raise SystemExit('Unexpected source definitions for ' + name)
    models.append({
        'alias': tp_alias, 'kind': 'template', 'format': 'opt', 'formatVersion': agreement['optFormat'],
        'rmVersion': agreement['rmVersion'], 'identity': opt['templateId'], 'derivation': 'generated-definition',
        'documentRef': template_ref, 'neutralModelRef': model_ref, 'dependencyRefs': [],
    })
    models.append({
        'alias': q_alias, 'kind': 'questionnaire', 'format': 'fhir', 'formatVersion': agreement['fhir'],
        'canonical': q['url'], 'businessVersion': q['version'], 'derivation': 'imported-definition',
        'documentRef': q_ref, 'dependencyRefs': [],
    })
    for row in agreement['items']:
        tp_node = {'modelAlias': tp_alias, 'graphKind': 'clinical', 'nodeId': row['nodeId'],
                   'sourceLocator': row['path']}
        q_node = {'modelAlias': q_alias, 'graphKind': 'form', 'nodeId': row['linkId'], 'linkId': row['linkId']}
        pairs.append((tp_node, q_node, mapping_ref))
    # Only the names of the mandatory execution parameters belong in a registration.
    return list(json.loads((folder / 'context.json').read_bytes()))


def route(direction, models, pairs, keys):
    forward = direction == 'forward'
    sources = [m['alias'] for m in models if (m['kind'] == 'template') == forward]
    targets = [m['alias'] for m in models if m['alias'] not in sources]
    bindings = []
    for template, question, mapping_ref in pairs:
        source, target = (template, question) if forward else (question, template)
        bindings.append({
            'id': '-'.join([direction, question['modelAlias'], question['linkId']]),
            'sourceEndpoints': [source], 'targetEndpoints': [target], 'parametersRef': mapping_ref,
            'property': 'value', 'disposition': 'selected',
        })
    return {
        'id': direction, 'direction': direction, 'pairedRouteId': 'reverse' if forward else 'forward',
        'sourceAliases': sources, 'targetAliases': targets,
        'implementationRef': {'id': 'clinical-data', 'version': '0.1.0', 'policy': 'synthetic-only'},
        'bindings': bindings,
        'scope': {
            'sourceEndpointRefs': [b['sourceEndpoints'][0] for b in bindings],
            'targetEndpointRefs': [b['targetEndpoints'][0] for b in bindings],
            'excludedEndpointRefs': [],
        },
        'contextRequirements': [
            {'key': key, 'type': 'string', 'scopeId': 'event', 'sourceKind': 'execution-context',
             'required': True, 'parameter': key} for key in keys
        ],
        'assembly': {
            'mode': 'one-to-one' if len(sources) == 1 else 'many-to-many',
            'groupKeys': ['subject', 'eventId', 'startTime'], 'orderPolicy': 'input-order',
            'missingPolicy': 'reject', 'conflictPolicy': 'reject', 'outputCardinality': 'one-per-input',
        },
    }


def package(name, title):
    documents, models, pairs = [], [], []
    selected = list(PAIRS) if name == 'batch' else [name]
    requirements = [add_pair(pair, '' if i == 1 else str(i), documents, models, pairs)
                    for i, pair in enumerate(selected, start=1)]
    if any(keys != requirements[0] for keys in requirements):
        raise SystemExit('Batch agreements need matching context keys')
    revision = {
        'id': 'synthetic-' + name, 'version': '1.0.0', 'title': title, 'usage': 'synthetic-review',
        'requestedDirections': DIRECTIONS, 'models': models,
        'routes': [route(direction, models, pairs, requirements[0]) for direction in DIRECTIONS],
    }
    raw = json.dumps(revision, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return {
        'schemaVersion': '1.0.0', 'kind': 'workbench-mapping-package', 'editingState': 'frozen',
        'revisionRef': document(documents, 'revision', raw), 'documents': documents, 'evidenceRefs': [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Check bytes without writing (default)')
    mode.add_argument('--write', action='store_true', help='Rebuild all three synthetic packages')
    args = parser.parse_args()
    if args.write:
        OUTPUT.mkdir(exist_ok=True)
    for name, title in [('measurements', 'Measurement notes'), ('medicines', 'Medicines you take'),
                        ('batch', 'Measurement notes and medicines')]:
        path = OUTPUT / (name + '-package.json')
        body = (json.dumps(package(name, title), ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        if args.write:
            path.write_bytes(body)
        elif not path.is_file() or path.read_bytes() != body:
            raise SystemExit('Workbench mapping package differs: ' + path.name)
    print('Three deterministic synthetic mapping packages reproduced.')


if __name__ == '__main__':
    main()
