"""Offline integrity on five redistributable, reviewed sources; not a full Stats NZ snapshot."""
import hashlib
from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode

from skillspulse import import_data
from skillspulse.db import import_release, list_releases
from skillspulse.quality import audit
from skillspulse.refresh import reconcile_release
from skillspulse.questions import answer
from skillspulse.server import create_server


class PublicDataGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.folder = Path(cls.tmp.name)
        cls.raw = cls.folder / 'raw'
        cls.db = cls.folder / 'reviewed.sqlite3'
        import_data.install_reviewed_small_sources(cls.raw)
        cls.parsed = [import_data.parse_mbie_snapshot(cls.raw / 'mbie-sep-2026-report-extract.csv')]
        cls.parsed.extend(import_data.parse_figure(cls.raw / f'figure-{group}.csv', group)
                          for group in import_data.FIGURE_TABLES)
        for metadata, specs, observations in cls.parsed:
            import_release(cls.db, metadata, specs, observations)

    def test_rebuilt_public_data_exact_and_provenance(self):
        result = audit(self.db, self.raw)
        self.assertTrue(result['ok'], result['failures'])
        self.assertEqual((len(result['releases']), result['series'], result['observations']), (5, 63, 2163))
        self.assertEqual(result['foreign_key_errors'], 0)
        self.assertTrue(all(r['raw_status'] == 'verified' for r in result['releases']))
        receipts = [reconcile_release(self.db, *parsed) for parsed in self.parsed]
        self.assertEqual(sum(r['observations'] for r in receipts), 2163)
        self.assertEqual({r['release_id'] for r in receipts}, {r['id'] for r in list_releases(self.db)})

    def test_no_cross_vintage_or_wrong_units(self):
        actual = answer(self.db, 'Waikato job advertisement index in the fourth quarter of 2025')
        self.assertEqual(actual['status'], 'ok')
        self.assertEqual(actual['observation']['period'], '2025-Q4')
        self.assertEqual(actual['observation']['value'], 191.3)
        self.assertIn('Index', actual['selection']['unit'])
        self.assertEqual(answer(self.db, 'Waikato job advertisement index 2026 Q3')['status'], 'unavailable')
        snap = answer(self.db, '招聘广告同比 奥克兰')
        self.assertEqual(snap['observation']['value'], -2)
        self.assertEqual(snap['selection']['unit'], 'Percent change (year-on-year)')
        self.assertEqual(snap['comparisons'], {})

    def test_local_http_question_report_matches_source(self):
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        state = self.folder / 'state'
        state.mkdir(exist_ok=True)
        server = create_server(self.db, port=0, workspace_path=state/'workspaces.json',
                               legacy_workspace_path=state/'legacy.json', watch_path=state/'watch.json',
                               freshness_path=state/'freshness.json', preferences_path=state/'preferences.json')
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        host, port = server.server_address
        self.assertEqual(host, '127.0.0.1')
        query = urlencode({'q': 'Waikato job advertisement index in the fourth quarter of 2025'})

        def fetch(path, expected=200):
            # Connect straight to this disposable listener; no proxy or global URL handler.
            conn = HTTPConnection(host, port, timeout=5)
            try:
                conn.request('GET', path)
                response = conn.getresponse()
                body = response.read()
                self.assertEqual(response.status, expected, body[:500].decode('utf-8', errors='replace'))
                return response.headers, body
            finally:
                conn.close()

        try:
            # Reproduce the strict empty-query behavior of Python 3.10 on all runtimes.
            def legacy_strict_parse(raw, *args, **kwargs):
                if not raw and kwargs.get('strict_parsing'):
                    raise ValueError('empty strict query')
                return parse_qs(raw, *args, **kwargs)
            with patch('skillspulse.server.urllib.parse.parse_qs', side_effect=legacy_strict_parse):
                _, body = fetch('/')
                self.assertIn(b'SkillsPulse', body)
                _, body = fetch('/api/releases')
                self.assertEqual(len(json.loads(body)), 5)
                for malformed in ('/api/question', '/api/question?not_a_parameter',
                                  '/api/question?q=one&q=two'):
                    _, body = fetch(malformed, expected=400)
                    self.assertIn('error', json.loads(body))
            _, body = fetch('/api/question?' + query)
            result = json.loads(body)
            self.assertEqual(result['observation']['value'], 191.3)
            self.assertEqual(result['observation']['period'], '2025-Q4')
            self.assertEqual(result['source']['dataset'], 'mbie-historical-region')
            self.assertEqual(result['source']['sha256'], import_data.FIGURE_TABLES['region']['sha'])
            headers, body = fetch('/api/report?' + query)
            self.assertIn('attachment', headers['Content-Disposition'])
            report = body.decode('utf-8-sig')
            self.assertIn('191.3', report)
            self.assertIn(result['source']['sha256'], report)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(), before)
