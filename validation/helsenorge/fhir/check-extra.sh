#!/usr/bin/env bash
# Compare the generated independent-form and ADL-derived drafts against R4 separately.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
review=(--mode extended --release 4.0.1 --date 2026-12-18 --output questionnaire)
python3 scripts/helsenorge.py localize examples/helsenorge/independent/contact.json \
  --mapping examples/helsenorge/independent/translations.json --language nn "${review[@]}" > "$work/contact.json"
python3 scripts/helsenorge.py localize examples/formats/generated/translated.json \
  --mapping examples/helsenorge/inspection-translations.json --language nb "${review[@]}" > "$work/inspection.json"
python3 scripts/validate-questionnaires.py "$work/contact.json" "$work/inspection.json" > "$work/actual.json"
cmp "$work/actual.json" validation/helsenorge/fhir/extra-evidence.json
