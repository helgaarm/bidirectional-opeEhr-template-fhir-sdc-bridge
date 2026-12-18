"""Isolated offline Helsenorge R4 review CLI. Build the generic core first."""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles/helsenorge"


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(3, "HN_ARGUMENTS (see --help)\n")


class Once(argparse.Action):
    def __call__(self, parser, namespace, value, option_string=None):
        if getattr(namespace, self.dest) is not None or not value:
            parser.error("Duplicate or empty argument")
        setattr(namespace, self.dest, value)


def parse():
    parser = Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("test", help="Run offline Java tests including byte-exact reproduction")
    for name in ("project", "localize", "inspect", "response", "task", "authoring"):
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument("source", type=Path)
        sub.add_argument("--release", required=True, choices=["4.0.1"], action=Once)
        sub.add_argument("--mode", required=True, choices=["strict", "extended"], action=Once)
        sub.add_argument("--date", required=True, metavar="YYYY-MM-DD", action=Once)
        outputs = ["report", "markdown"]
        if name in ("project", "localize"):
            sub.add_argument("--mapping", required=True, type=Path, action=Once)
            sub.add_argument("--language", required=True, action=Once)
            outputs.append("questionnaire")
        if name == "response":
            sub.add_argument("--response", required=True, type=Path, action=Once)
        if name == "authoring":
            sub.add_argument("--re-export", required=True, type=Path, action=Once,
                             help="Questionnaire or Structor searchset after editing for Helsenorge")
        sub.add_argument("--output", choices=outputs, action=Once, help="Default is the complete JSON report")
        sub.add_argument("--verify", type=Path, action=Once, help="Require this exact saved JSON report")
    return parser.parse_args()


def main():
    args = parse()
    with TemporaryDirectory() as folder:
        classes = ROOT / ".cache/core/classes"
        if not classes.exists() or any(os.pathsep in str(p) for p in (folder, ROOT)):
            raise ValueError
        options = dict(cwd=ROOT, timeout=90, stdin=subprocess.DEVNULL)
        locked = subprocess.check_output([sys.executable, "-IB", "scripts/core.py", "classpath"], **options,
                                         stderr=subprocess.DEVNULL).decode().rstrip("\n")
        cp = os.pathsep.join((folder, str(classes), locked))
        tests = sorted((PROFILE / "test").glob("*.java")) if args.action == "test" else []
        java = ["java", "-Xmx256m", "-XX:-UsePerfData", "-Dfile.encoding=UTF-8"]
        subprocess.run([*java, "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                        "-encoding", "UTF-8", "-source", "21", "-target", "21", "-cp", cp, "-d", folder,
                        *sorted((PROFILE / "src").glob("*.java")), *tests], check=True, **options)
        run = [*java, "-cp", cp]
        package = "org.openehr.bridge."
        if args.action == "test":
            if not tests:
                raise ValueError
            for test in tests:
                subprocess.run([*run, package + test.stem], check=True, **options)
            return 0

        def path(field):
            value = getattr(args, field, None)
            return str(value.absolute()) if value else ""

        return subprocess.run([*run, package + "HelsenorgeCli", args.action, args.release, args.mode, args.date,
                               path("source"), path("mapping"), getattr(args, "language", ""), path("response"),
                               args.output or "report", path("verify"), path("re_export")], **options).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.SubprocessError):
        sys.exit("Offline build or execution failed. Check Java 21 and run scripts/core.py build.")
