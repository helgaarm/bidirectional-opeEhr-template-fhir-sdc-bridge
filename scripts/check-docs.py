"""Check local Markdown targets and tracked-style JSON without network access."""

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

root = Path(__file__).resolve().parents[1]
errors = []
documents = list(root.glob("*.md"))
for folder in ("docs", "core", "contracts", "comparison", "validation", "examples", "formats", "profiles", "web/server",
               "deployment", "scripts"):
    documents.extend(path for path in (root / folder).rglob("*.md")
                     if not {"node_modules", "target", "bin", "obj", ".cache"}.intersection(path.relative_to(root).parts))
for document in documents:
    body = re.sub(r"```.*?```", "", document.read_text(), flags=re.S)
    for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", body):
        parsed = urlsplit(target.strip("<>"))
        if parsed.scheme or not parsed.path:
            continue
        resolved = document.parent / unquote(parsed.path)
        if not resolved.exists():
            errors.append(f"{document.relative_to(root)}: missing {target}")

json_files = []
for folder in ("mappings", "examples", "docs/research/evidence", "validation", "formats", "profiles", "web/examples",
               "web/server", "deployment", "scripts"):
    json_files.extend(path for path in (root / folder).rglob("*.json")
                      if not {"node_modules", ".cache", "test-results", "obj", "bin"}.intersection(path.relative_to(root).parts))
json_files.extend((root / "schemas").glob("*.json"))
json_files.extend((root / "contracts").glob("*.json"))
json_files.extend((root / "comparison/results").glob("*.json"))
json_files.extend((root / "comparison/fixtures").glob("*.json"))
for path in json_files:
    try:
        json.loads(path.read_text())
    except (ValueError, UnicodeError) as error:
        errors.append(f"{path.relative_to(root)}: invalid JSON: {error}")

if errors:
    print("\n".join(errors), file=sys.stderr)
    sys.exit(1)
print(f"Checked local links in {len(documents)} Markdown files and parsed {len(json_files)} JSON files.")
