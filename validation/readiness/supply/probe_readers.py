"""Check the Python import boundary in a fresh, private CPython 3.12 venv."""
from importlib.metadata import distributions
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODULES = {
    "attrs": {"attr", "attrs"}, "jsonschema": {"jsonschema"},
    "jsonschema-specifications": {"jsonschema_specifications"}, "lxml": {"lxml"},
    "referencing": {"referencing"}, "rpds-py": {"rpds"}, "typing-extensions": {"typing_extensions"},
}


def loaded():
    names = set()
    for name, module in tuple(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        path = Path(file).resolve()
        if {"site-packages", "dist-packages"}.intersection(path.parts):
            if not path.is_relative_to(Path(sys.prefix).resolve()):
                sys.exit("Unexpected package outside the private environment")
            names.add(name.partition(".")[0])
    return names


def packages(mode):
    bom = json.loads((HERE / f"workbench-{mode}.cdx.json").read_bytes())
    return [(c["name"], c["version"]) for c in bom["components"]
            if c.get("purl", "").startswith("pkg:pypi/")]


def check():
    if sys.prefix == sys.base_prefix or sys.version_info[:2] != (3, 12) or not sys.flags.isolated:
        sys.exit("Run with -IB in a dedicated CPython 3.12 virtual environment")
    # Do not import application code in an environment with additional packages.
    versions = [(d.name.lower().replace("_", "-"), d.version) for d in distributions()]
    pins = packages("formats")
    if packages("base") or {name for name, _ in pins} != MODULES.keys() or sorted(versions) != sorted(pins):
        sys.exit("Expected an empty base Python list and only seven locked wheels in a venv without pip")
    for mode, script in (("base", "web/server/serve.py"), ("formats", "scripts/formats.py")):
        expected = packages(mode)
        runpy.run_path(str(ROOT / script))
        if loaded() != set().union(*(MODULES[name] for name, _ in expected)):
            sys.exit("Python imports differ from the workbench inventory")
        print(f"{mode} loader matched {len(expected)} Python distributions")


if __name__ == "__main__":
    check()
