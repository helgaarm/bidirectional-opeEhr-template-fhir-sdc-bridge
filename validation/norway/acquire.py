"""Explicit public acquisition for the offline audit. Never imported by conversion code."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ckm
from terms import require

BASE = 'https://arketyper.no/ckm/rest/v1/'
MIRROR = 'https://codeload.github.com/Arketyper-no/ckm/tar.gz/9750bd16075543bd12827b8ec79c1a171deebe78'
PATH = re.compile(
    r'openapi\.json|subdomains/1078\.66\.3|(?:archetypes|templates)\?offset=0&size=1000'
    r'|archetypes/1078\.36\.2798\?asset-version=8&language=(?:en|nb|nn)'
    r'|archetypes/1078\.36\.\d+/adl\?asset-version=\d+'
    r'|templates/1078\.60\.\d+/(?:oet|opt)\?asset-version=\d+'
)


def obtain(folder, name, url):
    require(re.fullmatch(r'[a-z0-9][a-z0-9.-]*', name), "Invalid filename")
    require((name == ckm.ARCHIVE and url == MIRROR) or
            (url.startswith(BASE) and PATH.fullmatch(url[len(BASE):])), "Unreviewed endpoint")
    accept = 'application/json' if name.endswith('.json') or name.endswith('-list') else '*/*'
    _download(folder, name, url, ckm.LOCK['sources'][name]['sha256'], accept)


def _download(folder, name, url, expected, accept, status=200, language=None, comparison=None):
    """Receive an allowlisted request, verifying the status and bytes before linking the file."""
    require(re.fullmatch(r'[a-z0-9][a-zA-Z0-9.-]*', name) and (url.startswith(BASE) or url == MIRROR)
            and accept in {'*/*', 'application/json', 'application/xml', 'text/plain'}
            and language in {None, 'nb-NO', 'en-US'} and status in {200, 400, 404},
            "Invalid download parameters")
    target = folder / name
    if target.is_symlink() or target.exists():
        ckm.checked_bytes(target, expected, comparison=comparison)
        return
    headers = ['-H', 'Accept: ' + accept]
    if language:
        headers.extend(['-H', 'Accept-Language: ' + language])
    with TemporaryDirectory(dir=folder) as tmp:
        pending = Path(tmp) / 'incoming'
        # No user curl configuration, redirects, service credentials or arbitrary input URLs.
        response = subprocess.run(['curl', '-qsS', '--proto', '=https', '--max-time', '45',
                                   '--max-filesize', str(5 * ckm.MB), *headers,
                                   '-w', '%{http_code}', '-o', pending, url], check=True,
                                  timeout=50, capture_output=True, stdin=subprocess.DEVNULL)
        require(response.stdout == str(status).encode('ascii'), "Unexpected HTTP status")
        ckm.checked_bytes(pending, expected, comparison=comparison)
        os.link(pending, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--cache', type=Path, required=True, help='Private directory outside this checkout')
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument('--templates', action='store_true', help='Include the seven versioned OPT exports')
    selection.add_argument('--all', action='store_true', help='Include API snapshots and versioned exports')
    selection.add_argument('--chemistry', action='store_true', help='Separate history and language checks only')
    args = parser.parse_args()
    os.umask(0o077)
    folder = args.cache
    require(not folder.resolve().is_relative_to(HERE.parents[1]) and not folder.is_symlink(), "Private cache required")
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.stat()
    require(info.st_uid == os.getuid() and not info.st_mode & 0o077 and folder.is_dir(), "Private cache required")
    if args.chemistry:
        import chemistry_sources
        for name, req in chemistry_sources.requests().items():
            try:
                _download(folder, name, req['url'], req['sha256'], req['accept'], req['httpStatus'],
                          req.get('acceptLanguage'), chemistry_sources.comparison(name))
            except (OSError, ValueError, subprocess.SubprocessError):
                sys.exit(f'Chemistry source response changed or unavailable for {name}. Reassess separately.')
        print('Verified the private chemistry snapshot, including expected HTTP refusals.')
        return
    for name, source in ckm.LOCK['sources'].items():
        if args.all or name == ckm.ARCHIVE or (args.templates and name.endswith('.opt')):
            try:
                obtain(folder, name, source['url'])
            except (OSError, ValueError, subprocess.SubprocessError):
                sys.exit(f'Acquisition failed or source changed for {name}. Review new bytes separately.')
    print('Selected public inputs verified. Private review only.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError):
        sys.exit('Choose a private cache outside the repository.')
