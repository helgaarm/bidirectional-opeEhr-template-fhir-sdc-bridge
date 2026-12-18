#!/usr/bin/env bash
# Install the two library entry points' dependency tree outside the repository.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cache="$(realpath -m "${1:-${COMPARISON_CACHE:-$here/../../../bridge-comparison-cache}}")"
root="$(realpath "$here/../..")"
if [[ "$cache/" == "$root/"* || -L "$cache/typescript" ]]; then
  echo "Use a dedicated cache outside the repository" >&2
  exit 1
fi
mkdir -p "$cache/typescript"
cp "$here/package.json" "$here/package-lock.json" "$cache/typescript/"
cd "$cache"
pin() { node -p 'require(process.argv[1])[process.argv[2]]' "$here/source.json" "$1"; }
archive="$(pin archive)"
if [[ ! -e "$archive" ]]; then
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 \
    --retry 2 "$(pin url)" -o "$archive"
fi
printf '%s  %s\n' "$(pin sha256)" "$archive" | sha256sum -c -
tar --no-same-owner -xzf "$archive" -C typescript
cd typescript
npm ci --ignore-scripts --no-audit --no-fund --cache ../npm-cache
