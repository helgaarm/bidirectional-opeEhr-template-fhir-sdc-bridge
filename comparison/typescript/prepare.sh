#!/usr/bin/env bash
# Install the two library entry points' dependency tree outside the repository.
set -euo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd -P)"
cache="$(realpath -m "${1:-${COMPARISON_CACHE:-$here/../../../bridge-comparison-cache}}")"
root="$(realpath "$here/../..")"
if [[ "$cache/" == "$root/"* || -L "$cache/typescript" || -L "$cache/npm-cache" ]]; then
  echo "Use a dedicated cache outside the repository" >&2
  exit 1
fi
mkdir -p "$cache"
cd "$cache"
if [[ -e typescript ]]; then
  node "$here/verify.mjs" "$cache/typescript" || {
    echo "Stale installation. Use a fresh cache or move the old typescript directory aside." >&2
    exit 1
  }
  exit 0
fi
pin() { node -p 'require(process.argv[1])[process.argv[2]]' "$here/source.json" "$1"; }
archive="$(pin archive)"
if [[ -L "$archive" || ( -e "$archive" && ! -f "$archive" ) || ( ! -e "$archive" && "${npm_config_offline:-false}" == true ) ]]; then
  echo "Expected the pinned source archive in the cache" >&2
  exit 1
fi
if [[ ! -e "$archive" ]]; then
  curl -qfsSL --proto '=https' --proto-redir '=https' --max-time 120 \
    --retry 2 "$(pin url)" -o "$archive"
fi
printf '%s  %s\n' "$(pin sha256)" "$archive" | sha256sum -c -

# Never extract over a previous tree or expose an incomplete installation.
work="$(mktemp -d "$cache/.typescript.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT
cp "$here/package.json" "$here/package-lock.json" "$work/"
tar --no-same-owner -xzf "$archive" -C "$work"
(cd "$work" && npm ci --ignore-scripts --no-audit --no-fund --cache ../npm-cache)
node "$here/verify.mjs" "$work"
mv -T "$work" typescript
trap - EXIT
