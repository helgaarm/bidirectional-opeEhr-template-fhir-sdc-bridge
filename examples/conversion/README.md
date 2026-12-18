# Synthetic bench measurements

[measurements.json](measurements.json) is a fictional equipment form in the supported subset of Web Template 2.3. It contains no patient data. Its local codes, labels and unit symbols have no asserted clinical meaning.

Run from the repository root with Python 3, curl and Java 21 including the compiler module. The first command downloads missing checksum-locked Java dependencies. Later commands run locally.

```sh
python3 scripts/core.py --fetch build
source_file=examples/conversion/measurements.json
python3 scripts/core.py convert "$source_file" extended 2024-02-29 > .cache/bench-result.json
python3 scripts/core.py validate-conversion "$source_file" .cache/bench-result.json
python3 scripts/core.py explain "$source_file" .cache/bench-result.json
```

The extended result contains an experimental R4 Questionnaire for review. Six of seven source nodes are projected, including both groups. The required coded surface question is omitted and reported. This missing question alone prevents clinical use. Strict mode returns a blocked envelope with zero projected nodes, no Questionnaire and exit status 3.

| Source detail | What to verify |
| --- | --- |
| Trial group with `max=-1` | The canonical maximum is null. The group repeats. |
| Connected with `min=1` | WT occurrences alone cannot prove that a value is required. |
| Up to three equipment notes | The repeat flag leaves the maximum unenforced in the Questionnaire. |
| Cycle count | R4 integer has a narrower domain. The report records this difference. |
| Reading in `u` or `v` | Canonical units keep separate ranges, endpoint flags and precision. The Questionnaire leaves these constraints unenforced. |
| Mandatory surface with local codes | The canonical source fields retain both choices. The manifest marks the node as metadata only. |

Pass the **original bytes** to conversion and replay. Parsing and reserializing the input in JavaScript can change `-0.0100` or round `1.000000000000000001`. Replay checks reproducibility against the supplied input. It does not assess clinical equivalence or perform independent FHIR validation.

See the [mapping rules](../../docs/mappings/web-template-r4.md) and [end-to-end tests](../../core/src/test/java/org/openehr/bridge/ConversionTests.java).
