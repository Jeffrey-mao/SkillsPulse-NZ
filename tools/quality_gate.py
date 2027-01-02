"""Run the public source gate; optionally save commit-bound quality evidence."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True, encoding='utf-8').strip()


def snapshot():
    return {'commit': git('rev-parse', 'HEAD'), 'tree': git('rev-parse', 'HEAD^{tree}'),
            'clean_tracked_tree': not git('status', '--porcelain', '--untracked-files=all')}


def lint():
    """Syntax checks, not a whole-repo style rewrite: Python compiler, JS parser, whitespace."""
    paths = git('ls-files', '-z').rstrip('\0').split('\0')
    python_files = [p for p in paths if p.endswith('.py')]
    js_files = [p for p in paths if p.startswith('static/') and p.endswith('.js')]
    if not python_files or not js_files:
        raise RuntimeError('No Python or JavaScript source found')
    for name in python_files:
        compile((ROOT/name).read_bytes(), name, 'exec')
    if not shutil.which('node'):
        raise RuntimeError('Node.js is required for development syntax checks, not the application')
    for name in js_files:
        subprocess.run(['node', '--check', name], cwd=ROOT, check=True)
    subprocess.run(['git', 'show', '--format=', '--check', 'HEAD'], cwd=ROOT, check=True)
    subprocess.run(['git', 'diff', '--check', 'HEAD'], cwd=ROOT, check=True)
    return {'python_files': len(python_files), 'javascript_files': len(js_files), 'whitespace': 'passed'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, help='new JSON file, outside this checkout')
    args = parser.parse_args()
    start = snapshot()
    if args.receipt:
        if args.receipt.exists() or not start['clean_tracked_tree']:
            parser.error('receipt requires an unused destination and a clean, committed tracked tree')
        if args.receipt.resolve().is_relative_to(ROOT):
            parser.error('write receipts outside the source directory')
    checks = lint()
    print('Source syntax and whitespace:', checks, flush=True)
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        'tests.test_db.TestDB.test_identity_and_idempotence',
        'tests.test_db.TestDB.test_revisions_preserved',
        'tests.test_db.TestDB.test_invalid_and_duplicate_reject',
        'tests.test_questions.QuestionsFixture.test_latest_national_and_pp',
        'tests.test_questions.QuestionsFixture.test_suppressed_no_backfill',
        'tests.test_questions.QuestionsFixture.test_specific_past_and_no_data',
        'tests.test_questions.QuestionsFixture.test_mean_not_median_or_salary',
        'tests.test_questions.QuestionsFixture.test_report_has_evidence',
        'tests.test_questions.QuestionsFixture.test_english_written_calendar_quarters',
        'tests.test_questions.QuestionsFixture.test_single_quarter_is_not_a_range',
        'tests.test_quality_public_data',
        'tests.test_release_evidence',
        'tests.test_workspace_view_export',
    ])
    expected = suite.countTestCases()
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    unchanged = snapshot() == start
    ok = result.wasSuccessful() and expected == result.testsRun and not result.skipped and unchanged
    receipt = {
        'format': 'skillspulse-public-quality-v1', 'scope': 'offline-public-source-only',
        'source': start, 'environment': {'python': platform.python_version(), 'platform': platform.system(),
                                          'sqlite': sqlite3.sqlite_version,
                                          'node': subprocess.check_output(['node','--version'], text=True).strip()},
        'lint': checks, 'tests_run': result.testsRun, 'failures': len(result.failures),
        'errors': len(result.errors), 'skipped': len(result.skipped), 'unchanged': unchanged,
        'passed': bool(ok),
        'not_tested': ['full Stats NZ snapshot', 'real browser', 'native Windows portable',
                       'local model and experimental tenant harness'],
    }
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    if args.receipt:
        with args.receipt.open('x', encoding='utf-8') as output:
            json.dump(receipt, output, ensure_ascii=False, indent=2)
            output.write('\n')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
