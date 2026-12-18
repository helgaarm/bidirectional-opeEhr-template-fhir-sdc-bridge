"""Compare invented numeric tokens offline. Never read model files or infer a correction."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


TOKENS = ('7,3', '7.3', '73', '7.3x', '7,3x', '7,35')
# A dash marks rejection. Java also records how many characters it consumed.
JAVA = [
    'Java 21',
    'BigDecimal - 7.3 73 - - -',
    'nb-NO on 7.3 -@1 73 -@1 -@3 7.35',
    'nb-NO off 7.3 -@1 73 -@1 -@3 7.35',
    'en-US on 73 7.3 73 -@3 -@3 735',
    'en-US off -@1 7.3 73 -@3 -@1 -@1',
]
NODE = [
    'Node 24',
    'Number NaN 7.3 73 NaN NaN NaN',
    'parseFloat 7 7.3 73 7.3 7 7',
    'JSON.parse - 7.3 73 - - -',
]
DOTNET = [
    '.NET 10',
    'nb-NO on 7.3 - 73 - - 7.35',
    'nb-NO off 7.3 - 73 - - 7.35',
    'en-US on 73 7.3 73 - - 735',
    'en-US off - 7.3 73 - - -',
    'invariant on 73 7.3 73 - - 735',
    'invariant off - 7.3 73 - - -',
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('Probe.java', 'probe.mjs', 'Probe.cs'):
            shutil.copyfile(Path(__file__).with_name(name), Path(tmp, name))
        config = Path(tmp, 'NuGet.Config')
        config.write_text('<configuration><packageSources><clear/></packageSources></configuration>')
        env = dict(PATH=os.environ['PATH'], LANG='C.UTF-8', HOME=tmp, TMPDIR=tmp,
                   DOTNET_CLI_HOME=tmp, DOTNET_CLI_TELEMETRY_OPTOUT='1', DOTNET_NOLOGO='1',
                   DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='1')

        def check(expected, *command):
            try:
                result = subprocess.run(command, cwd=tmp, env=env, text=True, capture_output=True,
                                        timeout=60, check=True)
            except (OSError, subprocess.SubprocessError):
                raise SystemExit(f'Could not run {command[0]} (expected {expected[0]})') from None
            if result.stdout.splitlines() != expected:
                raise SystemExit(f'Unexpected locale check results for {command[0]} (expected {expected[0]})')

        check(JAVA, 'java', 'Probe.java', *TOKENS)
        check(NODE, 'node', 'probe.mjs', *TOKENS)
        check(['10.0.405'], 'dotnet', '--version')
        check(DOTNET, 'dotnet', 'run', '--file', 'Probe.cs', f'-p:RestoreConfigFile={config}',
              '-p:NuGetAudit=false', '-p:PublishAot=false', '-p:UseSharedCompilation=false', '--', *TOKENS)
    print('Synthetic locale checks passed for 6 tokens across 14 parser settings (Java, Node, .NET).')


if __name__ == '__main__':
    main()
