"""Verify source package membership and byte identity against committed Git."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from tools.release_evidence import inspect_zip, ROOT


class SourcePackageGate(unittest.TestCase):
    def test_exact_git_archive_and_modified_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            package = Path(folder) / 'source.zip'
            subprocess.run(['git','-c','core.autocrlf=false','-c','core.eol=lf','archive','--format=zip','--output=' + str(package),'HEAD'],
                           cwd=ROOT, check=True)
            verified = inspect_zip(package, 'source')
            self.assertEqual(verified['entries'], verified['source_files_verified'])
            modified = Path(folder) / 'mismatched.zip'
            with zipfile.ZipFile(package) as original, zipfile.ZipFile(modified, 'w') as target:
                for item in original.infolist():
                    content = original.read(item)
                    if item.filename == 'README.md':
                        content += b'\nDifferent unreviewed bytes\n'
                    target.writestr(item, content)
            with self.assertRaisesRegex(ValueError, 'Source bytes differ'):
                inspect_zip(modified, 'source')
