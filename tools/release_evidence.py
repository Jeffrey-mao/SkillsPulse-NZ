"""Tie a ZIP and public-gate receipt to an exact clean source commit; never publish."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import zipfile

from .quality_gate import ROOT, git, snapshot


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    return digest.hexdigest()


def source_files():
    return set(git('ls-files', '-z').rstrip('\0').split('\0'))


def git_bytes(path):
    return subprocess.check_output(['git', 'show', 'HEAD:' + path], cwd=ROOT)


def entries(archive):
    files = {}
    for item in archive.infolist():
        name = item.filename
        parts = PurePosixPath(name).parts
        if (not parts or name.startswith('/') or '\\' in name or ':' in name
                or '..' in parts or stat.S_ISLNK(item.external_attr >> 16)):
            raise ValueError('Unsafe archive entry')
        if item.is_dir():
            continue
        if name in files:
            raise ValueError('Duplicate archive entry')
        files[name] = item
    if len({name.casefold() for name in files}) != len(files):
        raise ValueError('Case-colliding archive paths')
    if sum(item.file_size for item in files.values()) > 200_000_000:
        raise ValueError('Unexpectedly large candidate archive')
    return files


def require_bytes(archive, files):
    for member, path in files.items():
        if archive.read(member) != git_bytes(path):
            raise ValueError('Source bytes differ from exact commit: ' + member)


def inspect_zip(package, kind):
    tracked = source_files()
    with zipfile.ZipFile(package) as archive:
        files = entries(archive)
        if kind == 'source':
            if set(files) != tracked:
                raise ValueError('Source ZIP must contain exactly all tracked files')
            require_bytes(archive, {name: name for name in tracked})
            return {'kind': kind, 'entries': len(files), 'source_files_verified': len(tracked)}
        required = {
            'app/' + name: name for name in tracked
            if name.startswith(('skillspulse/', 'static/', 'docs/')) or name in {'README.md', 'GLOSSARY.md'}
        }
        required.update({'launcher/' + name.removeprefix('tools/windows/'): name
                         for name in tracked if name.startswith('tools/windows/')})
        if not set(required) <= set(files):
            raise ValueError('Portable archive missing committed app/launcher files')
        require_bytes(archive, required)
        data = json.loads(archive.read('PACKAGE-MANIFEST.json'))
        records = data['files']
        if set(records) != set(files) - {'PACKAGE-MANIFEST.json'}:
            raise ValueError('Portable manifest must cover every non-manifest file exactly')
        for name, expected in records.items():
            content = archive.read(name)
            if expected != {'bytes': len(content), 'sha256': sha_bytes(content)}:
                raise ValueError('Portable manifest mismatch: ' + name)
        # Verify runtime against the independent file catalogue in committed Launcher.cs.
        runtime = dict(re.findall(r'\{"([^"]+)","([a-f0-9]{64})"\}',
                                  git_bytes('tools/windows/Launcher.cs').decode('utf-8-sig')))
        actual_runtime = {name.removeprefix('runtime/'): record['sha256']
                          for name, record in records.items() if name.startswith('runtime/')}
        if not runtime or runtime != actual_runtime:
            raise ValueError('Packaged runtime differs from committed trusted catalogue')
        launchers = {'SkillsPulse.exe', 'Stop SkillsPulse.exe', 'SkillsPulse AI.exe', 'SkillsPulse Maintenance.exe'}
        database_files = {'app/data/skillspulse.sqlite3', 'app/data/census-occupation.sqlite3'}
        raw_files = {'app/data/raw/business-employment-data-september-2026-quarter.zip',
                     'app/data/raw/labour-market-statistics-september-2026-quarter.zip',
                     'app/data/raw/mbie-sep-2026-report-extract.csv',
                     'app/data/reference/figure-nz-census-occupation-region-sex-2023.csv'}
        raw_files.update('app/data/raw/figure-' + group + '.csv'
                         for group in ('region', 'occupation', 'industry', 'skill'))
        if not database_files | raw_files <= set(records):
            raise ValueError('Portable archive must include reviewed data and reference files')
        expected_files = set(required) | database_files | raw_files | {'README-FIRST.txt'} | {
            'runtime/' + name for name in runtime}
        compiled = data.get('launcher_compiled')
        if compiled is True:
            expected_files |= launchers
            if any(not archive.read(name).startswith(b'MZ') for name in launchers):
                raise ValueError('Expected compiled native launcher files')
        elif compiled is not False:
            raise ValueError('Portable manifest must explicitly identify compiled/staging status')
        if set(records) != expected_files:
            raise ValueError('Unexpected or missing portable file; include only documented distribution assets')
        # Preserve exact data checksums separately; this is not data reconciliation or a device test.
        return {'kind': kind, 'entries': len(files), 'source_files_verified': len(required),
                'compiled_manifest': compiled,
                'data_files': {name: records[name] for name in sorted(database_files | raw_files)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--kind', choices=('source','portable'), required=True)
    parser.add_argument('--gate-receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    current = snapshot()
    if not current['clean_tracked_tree']:
        parser.error('clean committed tracked tree required')
    if args.output.exists() or args.output.resolve().is_relative_to(ROOT):
        parser.error('use an unused output path outside the checkout')
    receipt_bytes = args.gate_receipt.read_bytes()
    receipt = json.loads(receipt_bytes)
    if (receipt.get('format') != 'skillspulse-public-quality-v1'
            or receipt.get('scope') != 'offline-public-source-only'
            or receipt.get('source') != current or receipt.get('passed') is not True
            or receipt.get('unchanged') is not True or not receipt.get('tests_run')
            or any(receipt.get(key) != 0 for key in ('errors', 'failures', 'skipped'))):
        parser.error('expected a passing public gate receipt for the exact current committed tree')
    before = sha_file(args.package)
    checked = inspect_zip(args.package, args.kind)
    if sha_file(args.package) != before or snapshot() != current:
        parser.error('source or package changed during inspection')
    evidence = {
        'format': 'skillspulse-release-evidence-v1', 'source': current,
        'package': {'filename': args.package.name, 'bytes': args.package.stat().st_size,
                    'sha256': before, **checked},
        'public_gate_receipt_sha256': sha_bytes(receipt_bytes), 'public_tests': receipt['tests_run'],
        'package_integrity': 'passed',
        'windows_native_acceptance': 'not_tested_by_this_command',
        'full_data_reconciliation': 'not_tested_by_this_command',
        'publication_authorized': False,
        'note': 'Local reproducible integrity record, not signed attestation or production approval.',
    }
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(evidence, output, ensure_ascii=False, indent=2)
        output.write('\n')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
