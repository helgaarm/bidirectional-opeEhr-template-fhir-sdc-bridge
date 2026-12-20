"""Two clean directory builds with the same verified classpath and installed npm tree."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def command(args, cwd, timeout=180):
    env = {key: os.environ[key] for key in ("JAVA_HOME", "PATH", "HOME", "LANG", "BRIDGE_M2") if key in os.environ}
    env.update(TZ="UTC", LC_ALL="C.UTF-8", npm_config_offline="true", npm_config_ignore_scripts="true")
    return subprocess.check_output(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, timeout=timeout)


def digest_tree(folder):
    rows = {}
    for p in sorted(folder.rglob("*")):
        if p.is_symlink():
            raise ValueError("Link in output")
        if p.is_file():
            rows[p.relative_to(folder).as_posix()] = sha256(p.read_bytes()).hexdigest()
    if not rows:
        raise ValueError("Missing build output")
    return {"files": len(rows), "sha256": sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()}


def build(directory, cp):
    classes = directory / "classes"
    classes.mkdir()
    for src in ("core/src/main/java", "profiles/helsenorge/src", "web/src"):
        shutil.copytree(ROOT / src, directory / src)
    # The mapping editor imports types only. Keep fixtures and client runtimes out of the build.
    for name in ("contracts/typescript/contracts.ts", "web/server/Workbench.java", "web/index.html",
                 "web/package.json", "web/package-lock.json", "web/vite.config.ts", "web/tsconfig.json"):
        output = directory / name
        output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, output)
    java = sorted(str(p.relative_to(directory)) for p in directory.rglob("*.java"))
    command(["java", "-Xmx384m", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
             "-source", "21", "-target", "21", "-encoding", "UTF-8", "-cp", cp,
             "-d", "classes", *java], directory)
    output = command(["java", "-Xmx256m", "-cp", os.pathsep.join((str(classes), cp)),
                      "org.openehr.bridge.Main", "convert", "examples/conversion/measurements.json",
                      "extended", "2026-12-18"], ROOT)
    if output != (ROOT / "examples/conversion/generated-measurements.json").read_bytes():
        raise ValueError("Synthetic golden mismatch")
    (directory / "web/node_modules").symlink_to(ROOT / "web/node_modules", target_is_directory=True)
    command(["npm", "run", "build"], directory / "web")
    return {"classes": digest_tree(classes), "workbench": digest_tree(directory / "web/dist"),
            "exampleSha256": sha256(output).hexdigest()}


def main():
    cp = command([sys.executable, "-IB", "scripts/core.py", "classpath"], ROOT).decode().strip()
    with TemporaryDirectory() as first, TemporaryDirectory() as second:
        result = build(Path(first), cp)
        if result != build(Path(second), cp):
            raise ValueError("Build outputs differ")
    print(json.dumps({"schemaVersion": 1, "cleanDirectories": 2, "matched": True,
                      "scope": "same-toolchain-and-dependencies", **result}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError):
        sys.exit("Build reproduction failed. Check Java 21, the core cache, web installation and golden output.")
