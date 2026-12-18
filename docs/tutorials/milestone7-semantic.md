# Review a proposed openEHR mapping

A question labelled “Asthma” might refer to the person filling in the form or to their family. In this walkthrough, the bridge finds **two** elements with identical wording, type and repetition. Only one carries the same versioned question code. It remains a proposal until separate review.

Use only synthetic definitions. No clinical repository, model provider, credentials or terminology service is needed. Run at the repository root with Python 3.12 and JDK 21. On first use, `python3 scripts/core.py --fetch build` downloads the seven locked JARs with curl. Later runs use the verified local cache. Set `BRIDGE_M2` if you keep it elsewhere. Each `core.py` invocation recompiles the library. The [client examples](../../examples/semantic-clients/) use prebuilt classes.

## 1. Compare two contexts

```sh
set -eu
umask 077
work=$(mktemp -d)
h=examples/semantic/history
set -- "$h/questionnaire.json" "$h/catalog.json" - "$h/personal.json" "$h/family.json"
python3 scripts/core.py semantic-explain "$@" > "$work/history.md"
cmp "$work/history.md" "$h/review.md"
python3 scripts/core.py semantic-discover "$@" > "$work/history.json"
```

Compare the [form](../../examples/semantic/history/questionnaire.json), [catalogue](../../examples/semantic/history/catalog.json) and [review](../../examples/semantic/history/review.md). Both target paths end in `items[at0002]/value` and score 100/100. The personal-history binding has the same code triple. The family-history binding uses a different code and has no map. The dash selects **no ConceptMap**. Neither a local node ID nor a caption identifies the subject. Removing the item code leaves both unresolved.

## 2. Discover two equipment references

```sh
q=mappings/openehr/reuse-demo-questionnaire.json
wt=examples/poc/template.json
ex=examples/semantic
set -- "$q" "$ex/catalog.json" "$ex/concept-map.json" "$wt"
python3 scripts/core.py semantic-discover "$@" > "$work/discovery.json"
python3 scripts/core.py semantic-explain "$@" > "$work/equipment.md"
cmp "$work/equipment.md" "$ex/review.md"
python3 scripts/core.py semantic-draft "$@" > "$work/pending.json"
```

[Inspect the four pairs](../../examples/semantic/review.md). A synthetic [R4 ConceptMap](../../examples/semantic/concept-map.json) supplies two directional assertions. The other pairs fail type and occurrence checks. Compare the source and target versions, codes, group scopes and loss entries in the JSON. Without this map, the same two shapes still match and **zero** pairs are eligible.

```sh
python3 scripts/core.py semantic-discover "$q" "$ex/catalog.json" - "$wt" > "$work/no-map.json"
```

The pending file has no reviewer or approvals. A reviewer must examine the definitions and constraints, fill in each decision and issue an independent digest through a trusted review process. Do not compute a trust pin from an incoming document. Read the [review rules](../mappings/semantic-review.md) before using a decision file.

## 3. Reproduce a synthetic review and replay the rules

The [test record](../../examples/semantic/fixture-review.json) simulates the review assertions for **equipment only**. The reviewer is fictional. No person signed off, and these public test digests grant no authority outside this example.

```sh
fixture="$ex/fixture-review.json"
pin=55708127de014bb4399a4e30cb0f75eb4f697757e06788fff95e249cadd2c12e
python3 scripts/core.py semantic-review "$fixture" "$pin" "$@" > "$work/receipt.json"
python3 scripts/core.py semantic-export "$fixture" "$pin" "$@" > "$work/rules.json"
cmp "$work/rules.json" mappings/openehr/semantic-equipment-test.json
python3 scripts/core.py semantic-verify "$work/rules.json" "$fixture" "$pin" "$@"
rulepin=45b6d8acd2a72c4b22185da5371e0b52e9c77da329b716655acf12939ee4b0b7
python3 scripts/core.py reuse "$q" "$wt" "$work/rules.json" "$rulepin" > "$work/plan.json"
```

The receipt says `verified` with `scope=review-only`. The independent use of the earlier `reuse` command produces `status=review` with two conditional references. It does not consume the catalogue, ConceptMap or suggestion provider. Clinical approval is false and the plan still reports missing clinical context. Do not use this rule set to write answers or populate a clinical template.

Try removing the ConceptMap while retaining the original decision file. The command must refuse it with `STALE_REVIEW` and exit 3.

```sh
rc=0
python3 scripts/core.py semantic-review "$fixture" "$pin" "$q" "$ex/catalog.json" - "$wt" || rc=$?
test "$rc" = 3
```

## 4. Inspect the optional suggestion channel

```sh
python3 scripts/core.py semantic-request "$@" > "$work/features.json"
python3 scripts/core.py semantic-simulate "$@" > "$work/simulation.json"
python3 scripts/core.py semantic-assess "$ex/advice-response.json" "$@" > "$work/advice.json"
cmp "$work/simulation.json" "$work/advice.json"
```

The [local simulation](../mappings/semantic-advice.md) uses a deterministic test double. Its input contains only request tokens, candidate tokens, evidence categories and word-overlap scores. Its output points back to the local discovery. Both suggestions require human review. No language model or network is used by these commands.

## 5. Check the real template example separately

Use the [pinned EHRbase test model](../comparison/fixtures.md) already downloaded to a private `COMPARISON_CACHE` outside the checkout. Acquisition instructions are in the [validation notes](../research/milestone7-validation.md).

```sh
python3 scripts/core.py semantic-discover mappings/openehr/reuse-temperature-questionnaire.json \
  "$ex/temperature-catalog.json" - "$COMPARISON_CACHE/inputs/multi_occurrence.json" > "$work/temperature.json"
```

The bridge finds an OBSERVATION event value within two repeated groups. It retains the unit constraints and marks the pair unresolved. The catalogue points to a path without supplying a terminology binding. The matching alias yields a score of 100 and supplies no evidence about clinical equivalence. Keep this result private under the [model licensing restrictions](../research/licensing-analysis.md).
