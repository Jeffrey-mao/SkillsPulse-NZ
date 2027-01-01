"""Exact narrow-window exports and safe clickable original-source links."""
import csv,io,unittest
from pathlib import Path
from unittest.mock import patch
from skillspulse.decision_brief import _trend_window,trend_window_html,trend_window_csv
from skillspulse.query_cache import list_releases

DB=Path(__file__).resolve().parents[1]/'data/skillspulse.sqlite3'

class ChartEvidenceTests(unittest.TestCase):
 def args(self):
  release=next(r['id'] for r in list_releases(DB) if r['dataset']=='stats-bed')
  return DB,release,'BDCQ.SEE2065A','2013-Q2','2013-Q3'
 def test_actual_narrow_window_preserves_exact_digits_and_source_link(self):
  args=self.args();rows=list(csv.DictReader(io.StringIO(trend_window_csv(*args).decode('utf-8-sig'))));report=trend_window_html(*args).decode()
  self.assertEqual([(r['quarter'],r['value'],r['source_raw']) for r in rows],[('2013-Q2','16.529076','16.529076'),('2013-Q3','16.528969','16.528969')])
  self.assertTrue(all(r['unit']=='NZD million' for r in rows))
  self.assertIn('href="'+rows[0]['source_url']+'" target="_blank" rel="noopener noreferrer"',report)
  self.assertIn(rows[0]['window_sha256'],report)
 def test_untrusted_non_https_and_userinfo_sources_not_links(self):
  args=self.args();shared,observations=_trend_window(*args)
  cases=('javascript:alert(1)','https://user@example.com/private','https://[bad','http://example.com/source')
  for case in cases:
   with self.subTest(case=case),patch('skillspulse.decision_brief._trend_window',return_value=(shared|{'source_url':case,'licence':case},observations)):
    report=trend_window_html(*args).decode()
    self.assertNotIn('href="'+case+'"',report)
    self.assertIn(case,report)
if __name__=='__main__':unittest.main()
