#!/usr/bin/env bash
# Fetch only this pinned public model, never a URL supplied in an input.
set -euo pipefail
cd "$(dirname "$0")/.."
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
if [[ -n "${POC_CACHE:-}" ]]; then
  cp "$POC_CACHE/multi_occurrence.json" "$temp/wt.json"
else
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 60 \
  https://raw.githubusercontent.com/ehrbase/openEHR_SDK/53675f9390e9de8e2e3ea06bddf72dac54c28c91/test-data/src/main/resources/webtemplate/multi_occurrence.json \
  -o "$temp/wt.json"
fi
echo "d14c4b011bdee846c5a5da173a7746e580c701a01b626af4a01866d12c690cef  $temp/wt.json" | sha256sum -c - >&2
node poc/cli.mjs "$temp/wt.json" --preview --answers examples/poc/temperature-answers.json
