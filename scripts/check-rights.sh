#!/usr/bin/env bash
# Check committed records without access to the registries, Docker or private caches.
set -euo pipefail
cd "$(dirname "$0")/.."
for family in helsenorge image java models npm nuget validator wheels; do
    directory="validation/readiness/rights/$family"
    python3 -IB "$directory/check.py"
    python3 -IB -m unittest discover -s "$directory" -v
done
python3 -IB validation/readiness/rights/image/notices.py
python3 -IB validation/readiness/rights/image/gaps.py
