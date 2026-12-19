# Synthetic inputs for independent review

Use this page before opening the engineering observations. The owner defines the intended use, exclusions and accountable clinical authority and selects qualified independent reviewers. Keep production use blocked. These sheets prepare four generic cases only. Clinical review remains outstanding.

## First pass

Give each reviewer this page, the agreed scope and one relevant source sheet at a time. Keep the files offline. For each direction, record the following in the controlled review system before inspecting any bridge results.

- Identify the scenario, source digests and versions. Describe what each source asserts, who it concerns, when it applies and what remains unknown.
- Record acceptable outputs or refusals and the reasons. Consider structure, meaning, behaviour and display separately, including any untested dimensions.
- Devise an additional synthetic counterexample for each scenario. Preserve independent expectations, their UTC timestamp and their digest before comparison.

Keep reviewer information and decisions outside this repository. Checksums identify bytes only. No sheet or check grants authority to use the bridge clinically.

## Preparing a sheet

From the repository root with Python 3.12, run the checks and select an ID. Only the last command emits a sheet. Keep its standard output local and out of logs.

```sh
python3 -IB validation/readiness/clinical/packet.py --check
python3 -IB validation/readiness/clinical/test_packet.py -v
python3 -IB validation/readiness/clinical/packet.py --emit G3.1
```

| IDs | Inputs and direction |
|---|---|
| G3.1, G3.4 | Measurement Composition and external context to QuestionnaireResponse |
| G3.2, G3.3, G3.5 | Measurement QuestionnaireResponse and external context to Composition |
| G4.1, G4.4 | Measurement population request to in-progress QuestionnaireResponse |
| G4.2, G4.3 | Measurement submission to draft Composition |
| G5.1 | Medicines submission to draft Composition |
| G8.1, G8.2, G8.3 | Questionnaire, catalogue and two Web Templates for definition discovery, without a ConceptMap |

G3–G5 use FHIR R4 4.0.1, openEHR RM 1.1.0, draft OPT XML v1 and mapping version 1.0.0. G4 and G5 use SDC 4.0.0. G8 uses Web Template 2.3. The run date on a sheet is separate from the supplied clinical times.

## Reproducibility

The [index](../../validation/readiness/clinical/packet.json) binds 13 scenarios to 16 original file digests and eight edited payload digests. Each sheet includes input names, byte counts and SHA-256 digests. Count from immediately after each header line and exclude sheet separators. Preserve JSON number spellings, array order and time offsets. The edited inputs use compact ASCII JSON with sorted object keys. The two model files are pinned in full. Sheets expose only the UTF-8 XML from each model’s `/opt/xml`. Use the sheets alone for the first pass.

The [preparation script](../../validation/readiness/clinical/packet.py) checks all fixed inputs and the index before emitting anything. It accepts no input files, runs no conversion and requires no Java or network. If the check fails, investigate the drift before using the material. Reconcile the scenarios with the corresponding engineering tests whenever those tests change.
