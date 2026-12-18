#!/usr/bin/env bash
# Optional independent validation. Fetch pinned artifacts into a private, disposable cache.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -n "${POC_CACHE:-}" ]]; then
  POC_CACHE="$(realpath -e -- "$POC_CACHE")"
  test -d "$POC_CACHE"
  export POC_CACHE
fi
temp="$(mktemp -d)"
trap 'rm -rf -- "$temp"' EXIT
node poc/cli.mjs examples/poc/template.json --answers examples/poc/answers.json > "$temp/subset.json"
bash scripts/poc-real.sh > "$temp/preview.json"
cd "$temp"
node --input-type=commonjs <<'JS'
const fs = require('node:fs');
for (const name of ['preview', 'subset']) {
  const result = require('./' + name + '.json');
  for (const key of ['questionnaire', 'response']) {
    fs.writeFileSync(name + '-' + key + '.json', JSON.stringify(result[key], null, 2));
  }
}
const mutant = require('./preview-response.json');
mutant.item[0].item[0].item[0].item[0].answer = [{ valueBoolean: true }];
fs.writeFileSync('mutant.json', JSON.stringify(mutant));
JS

fetch_checked() {
  if [[ -n "${POC_CACHE:-}" ]]; then
    cp "$POC_CACHE/$2" "$2"
  else
    curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 180 --retry 1 "$1" -o "$2"
  fi
  echo "$3  $2" | sha256sum -c -
}
fetch_checked https://github.com/hapifhir/org.hl7.fhir.core/releases/download/7.0.10/validator_cli.jar \
  validator_cli.jar ffbde7e60e6a949a0bc6f73461732f06f47fad96e2df13bd95094c83e5143e37
while read -r name version hash; do
  url="https://packages2.fhir.org/packages/$name/$version"
  if [[ "$name" == hl7.fhir.r4.core ]]; then url=https://hl7.org/fhir/R4/hl7.fhir.r4.core.tgz; fi
  fetch_checked "$url" "$name.tgz" "$hash"
  folder=".fhir/packages/$name#$version"
  mkdir -p "$folder"
  tar -xzf "$name.tgz" -C "$folder"
done <<'PACKAGES'
hl7.fhir.r4.core 4.0.1 b090bf929e1f665cf2c91583720849695bc38d2892a7c5037c56cb00817fb091
hl7.fhir.xver-extensions 0.1.0 f3bb9fa2083402e88a02b41f433655274e8a1cca563211c8f7ba6fd0badf537a
hl7.terminology.r4 6.2.0 79404c9cc95491fc0155627cd039c401a6eb4748175328131e91b709a41300e2
hl7.fhir.uv.extensions.r4 5.2.0 b406e75575f05676559d0759770c5939d023ee72fb2ef38e0b3259328487720a
hl7.terminology 6.2.0 33812712a778100539b4f848a1d62c2a8e05357b550332ae8001eee56b34fde0
hl7.fhir.uv.extensions 5.2.0 98624befeea2aee003393f95a4b718c6c28a9f8bf0f11d7e568509c56c278987
hl7.fhir.uv.extensions.r5 5.1.0 493de27b4081903a69e182e29e6d30a19390c27d168c9fca95fbb04c1898292c
hl7.terminology.r5 6.2.0 4b492a0721d96f8c848142b581b1c87b58d427c358ec4b04be059d1b13d0d894
PACKAGES

validate() {
  timeout 180s java -Xmx2g -Duser.home="$PWD" -Djava.io.tmpdir="$PWD" -jar validator_cli.jar \
    -version 4.0.1 -tx n/a -no-http-access -allow-example-urls true \
    -ig preview-questionnaire.json -ig subset-questionnaire.json -questionnaire required "$@"
}
validate preview-questionnaire.json preview-response.json subset-questionnaire.json subset-response.json | tee valid.log
test "$(grep -c '^Success: 0 errors' valid.log)" = 4
if validate mutant.json > negative.log 2>&1; then
  echo 'Unexpected acceptance of the deliberately wrong answer type' >&2
  exit 1
fi
tail -n 8 negative.log
grep -q 'Answer value must be of the type Quantity not boolean' negative.log
