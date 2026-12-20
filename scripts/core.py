#!/usr/bin/env python3
"""Build and invoke the Java reference library with a checksum-locked classpath."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import NamedTemporaryFile


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid core arguments (see --help)\n")


def run_bounded(command, **options):
    # Raw subprocess exceptions contain argument values, including local input paths.
    try:
        return subprocess.run(command, **options)
    except subprocess.TimeoutExpired:
        sys.exit("Bridge process timed out.")
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Bridge process failed.")


ROOT = Path(__file__).resolve().parents[1]
parser = Parser(description=__doc__, allow_abbrev=False)
parser.add_argument('--m2', type=Path, default=os.environ.get('BRIDGE_M2', ROOT / '.cache/m2'))
parser.add_argument('--fetch', action='store_true', help='Acquire only missing pinned Maven Central JARs')
parser.add_argument('command', choices=['build', 'test', 'validate', 'assess', 'classpath', 'inspect', 'convert',
                                       'validate-conversion', 'explain', 'inspect-r4', 'reverse',
                                       'author', 'author-diff', 'verify-authoring', 'export-authoring', 'explain-authoring',
                                       'inspect-clinical', 'check-clinical', 'scoped', 'absence', 'family-interview',
                                       'verify-reverse', 'export-opt', 'explain-reverse', 'reuse', 'inspect-fhir',
                                       'reverse-fhir', 'verify-reverse-fhir', 'export-opt-fhir', 'explain-reverse-fhir',
                                       'clinical-data', 'data-header', 'sdc', 'sdc-verify', 'sdc-export', 'sdc-explain',
                                       'semantic-discover', 'semantic-explain', 'semantic-draft', 'semantic-review',
                                       'semantic-export', 'semantic-verify', 'semantic-request', 'semantic-assess',
                                       'semantic-sample', 'semantic-simulate'])
parser.add_argument('arguments', nargs='*')
args = parser.parse_args()
JARS = runpy.run_path(str(ROOT / "scripts/locked_jars.py"))


def core_jar(cache, digest, relative):
    path = JARS["artifact"](cache, relative)
    if not path.exists():
        if not args.fetch:
            sys.exit('Missing locked dependency; use --fetch during acquisition or supply --m2 cache')
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False) as file:
                temporary = Path(file.name)
                run_bounded(['curl', '-qfsS', '--proto', '=https', '--max-filesize', '8388608',
                             '--retry', '4', '--retry-max-time', '90', '--max-time', '120',
                             'https://repo.maven.apache.org/maven2/' + relative],
                            stdout=file, check=True, timeout=215)
            JARS["verify"](temporary, digest, 8 * JARS["MIB"])
            temporary.replace(path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    else:
        JARS["verify"](path, digest, 8 * JARS["MIB"])
    return str(path)


try:
    cache = args.m2.resolve()
    paths = []
    for line in (ROOT / 'core/dependencies.sha256').read_text().splitlines():
        digest, relative = line.split()
        paths.append(core_jar(cache, digest, relative))
    if not paths or len(paths) != len(set(paths)):
        raise ValueError
except (ValueError, RuntimeError, OSError):
    sys.exit("Invalid locked Java dependency or cache.")
classpath = os.pathsep.join(paths)
if args.command == 'classpath':
    print(classpath)
    sys.exit(0)
build = ROOT / '.cache/core/classes'
build.mkdir(parents=True, exist_ok=True)
sources = sorted((ROOT / 'core/src/main/java').rglob('*.java'))
if args.command == 'test':
    sources += sorted((ROOT / 'core/src/test/java').rglob('*.java'))
run_bounded(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-source', '21', '-target', '21',
                '-encoding', 'UTF-8', '-cp', classpath, '-d', str(build), *map(str, sources)],
               check=True, cwd=ROOT, timeout=90)
if args.command != 'build':
    options = [] if args.command == 'test' else [args.command, *args.arguments]
    suites = ['ContractTests', 'AuthoringTests', 'ClinicalTimeTests', 'ClinicalMeasureTests', 'ClinicalModelTests',
              'ScopedFhirTests', 'ScopedOptTests', 'ScopedMappingTests', 'ScopedNarrativeTests', 'SdcPublicationTests',
              'AbsenceResponseTests', 'AbsenceTreeTests', 'AbsenceTests',
              'AbsenceCompositionTests', 'AbsenceRecordTests',
              'FamilyNarrativeTests', 'NarrativeTransferTests', 'FamilyPermutationTests', 'FamilyInterviewTests',
              'ConversionTests', 'FhirR4ImporterTests', 'OptDraftTests',
              'ArchetypeReuseTests', 'ReverseTests', 'VersionedFhirTests', 'ResponseDataTests', 'CompositionDataTests',
              'ClinicalDataTests', 'MappingWorkbenchTests', 'SdcAqlTests', 'SdcPopulationTests', 'SdcExpressionTests',
              'SdcObservationTests', 'SdcStatementTests', 'SemanticIndexTests', 'SemanticTerminologyTests',
              'SemanticAdviceTests', 'SemanticBridgeTests']
    mains = ['org.openehr.bridge.' + name for name in (suites if args.command == 'test' else ['Main'])]
    for main in mains:
        run = run_bounded(['java', '-Xmx256m', '-cp', str(build) + os.pathsep + classpath,
                              main, *options], cwd=ROOT, timeout=90)
        if run.returncode:
            sys.exit(run.returncode)
