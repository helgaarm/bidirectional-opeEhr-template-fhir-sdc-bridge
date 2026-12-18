"""Reproduce non-converting assessment examples with explicit dates and raw-byte locks."""
import argparse
import json
import os
from pathlib import Path
import subprocess

root=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--m2', default=str(root/'.cache/m2'))
p.add_argument('--write', action='store_true')
a=p.parse_args()
base=['python3','scripts/core.py','--m2',a.m2]
subprocess.run([*base,'build'],cwd=root,check=True,timeout=90)
cp=subprocess.check_output([*base,'classpath'],cwd=root,text=True).strip()
for model,direction,mode,name,code in [
    ('temperature','forward','strict','temperature-strict',3),
    ('boolean','forward','extended','boolean-extended',0),
    ('questionnaire','reverse','strict','questionnaire-reverse',3),
]:
    result=subprocess.run(['java','-Xmx256m','-cp',str(root/'.cache/core/classes')+os.pathsep+cp,
        'org.openehr.bridge.Main','assess',f'examples/canonical/{model}.json','examples/registry/draft.json',
        direction,mode,'2026-12-18'],cwd=root,text=True,capture_output=True,timeout=60)
    assert result.returncode==code, f'assessment failed: {name}'
    value=json.loads(result.stdout)
    assert value['coverage']['structural']['covered']==value['coverage']['semantic']['covered']==0
    path=root/'examples/reports'/f'{name}.json'
    rendered=json.dumps(value,indent=2,ensure_ascii=False)+'\n'
    if a.write:path.write_text(rendered)
    else:assert path.read_text()==rendered, f'example drift: {name}'
print('Three deterministic planning assessments verified; no conversion or semantic coverage claimed.')
