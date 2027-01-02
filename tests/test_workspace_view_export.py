"""Current-view evidence handoff: exact revision, items and order; no saved changes."""
import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler

from skillspulse.db import Series, Observation, import_release
from skillspulse.server import create_server
from skillspulse.workspace import make_item, WorkspaceConflict
from skillspulse.workspace_catalog import WorkspaceCatalog, CATALOG_FORMAT, CATALOG_VERSION, new_board


def read_csv(data):
    return list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))


class WorkspaceViewExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.db = self.folder/'fixture.sqlite3'
        meta = dict(dataset='fixture-view', title='Synthetic view export test fixture',
                    published='2026-12-01', retrieved='2026-12-31',
                    source_url='https://example.invalid/source',
                    download_url='https://example.invalid/download',
                    attribution='Synthetic fixture, not official statistics',
                    licence_url='https://example.invalid/licence',
                    sha256=hashlib.sha256(b'synthetic view').hexdigest(),
                    filename='fixture.csv', bytes=14, notes='Fixture only')
        series = [Series(s,n,'Region','Percent rate','Actual',{'Region':n},'Unemployment rate')
                  for s,n in (('s1','Alpha'),('s2','Beta'),('s3','Gamma'))]
        obs = [Observation(s,q,v,'F' if v is not None else 'Suppressed','' if v is None else str(v))
               for s,q,v in (('s1','2025-Q3',5.3),('s1','2026-Q3',5.7),
                             ('s2','2025-Q3',6.0),('s2','2026-Q3',6.3),('s3','2025-Q3',None))]
        release=import_release(self.db,meta,series,obs)['release_id']
        def item(ids,quarter):
            return make_item(self.db,{'kind':'comparison' if len(ids)>1 else 'observation',
                                      'release':release,'series':ids,'period':quarter})
        self.a=item(['s1'],'2025-Q3')
        self.b=item(['s2'],'2025-Q3')
        self.partial=item(['s2','s3'],'2025-Q3')
        self.unresolved=item(['s1'],'2026-Q3');self.unresolved['digest']='f'*64
        self.other=item(['s2'],'2026-Q3')
        self.board=new_board('Synthetic evidence board',items=[self.a,self.b,self.partial,self.unresolved])
        self.second=new_board('Not selected',items=[self.other])
        self.path=self.folder/'workspaces.json'
        self.path.write_text(json.dumps({'format':CATALOG_FORMAT,'version':CATALOG_VERSION,
                                         'revision':9,'active_id':self.board['id'],
                                         'boards':[self.board,self.second],'migration':None}))
        self.workspace=WorkspaceCatalog(self.db,self.path,self.folder/'legacy.json')
        self.before=self.path.read_bytes()

    def test_selection_only_order_partial_missing_and_full_export_unchanged(self):
        rows=read_csv(self.workspace.export('csv-view',9,self.board['id'],
                                           [self.partial['id'],self.a['id']]))
        self.assertEqual([r['item_id'] for r in rows],[self.partial['id']]*2+[self.a['id']])
        self.assertEqual([r['series_id'] for r in rows],['s2','s3','s1'])
        self.assertEqual([r['value'] for r in rows],['6.0','','5.3'])
        self.assertEqual([r['coverage'] for r in rows],['partial','partial','complete'])
        self.assertTrue(all(r['source_sha256'] and r['evidence_sha256'] for r in rows))
        self.assertTrue(all(r['export_scope']=='current_view' and r['exported_item_count']=='2'
                            and r['workspace_item_count']=='4' for r in rows))
        all_rows=read_csv(self.workspace.export('csv',9,self.board['id']))
        self.assertEqual([r['item_id'] for r in all_rows],
                         [self.a['id'],self.b['id'],self.partial['id'],self.partial['id'],self.unresolved['id']])
        self.assertNotIn('export_scope',all_rows[0])
        full_backup=json.loads(self.workspace.export('json',9,self.board['id']))
        self.assertEqual(len(full_backup['items']),4)
        unresolved=read_csv(self.workspace.export('csv-view',9,self.board['id'],[self.unresolved['id']]))
        self.assertEqual(unresolved[0]['evidence_state'],'unverified')
        self.assertEqual(unresolved[0]['value'],'')
        self.assertEqual(self.path.read_bytes(),self.before)

    def test_refuse_wrong_scope_stale_missing_duplicate_unknown_and_extra_selection(self):
        with self.assertRaises(WorkspaceConflict):
            self.workspace.export('csv-view',8,self.board['id'],[self.a['id']])
        with self.assertRaises(WorkspaceConflict):
            self.workspace.export('csv-view',9,self.second['id'],[self.other['id']])
        with self.assertRaises(WorkspaceConflict):
            self.workspace.export('csv-view',9,self.board['id'],[self.other['id']])
        for ids in ([],None,[self.a['id'],self.a['id']],['not-an-id']):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.workspace.export('csv-view',9,self.board['id'],ids)
        with self.assertRaises(ValueError):
            self.workspace.export('csv',9,self.board['id'],[self.a['id']])
        self.assertEqual(self.path.read_bytes(),self.before)

    def test_real_loopback_endpoint_current_view_exact_request_and_stale_refusal(self):
        p=self.folder
        server=create_server(self.db,port=0,workspace_path=self.path,legacy_workspace_path=p/'legacy.json',
                             watch_path=p/'watch.json',preferences_path=p/'prefs.json',freshness_path=p/'fresh.json')
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        origin=f'http://127.0.0.1:{server.server_port}'
        opener=build_opener(ProxyHandler({}))
        def request(**params):
            return opener.open(origin+'/api/workspace/export?'+urlencode(params),timeout=5)
        try:
            with request(format='csv-view',revision=9,board=self.board['id'],items=self.a['id']) as resp:
                self.assertIn('skillspulse-workspace-view.csv',resp.headers['Content-Disposition'])
                self.assertEqual([r['item_id'] for r in read_csv(resp.read())],[self.a['id']])
            for params,code in [
                ({'format':'csv-view','revision':9,'board':self.board['id']},400),
                ({'format':'csv-view','revision':9,'board':self.board['id'],'items':''},400),
                ({'format':'csv-view','revision':8,'board':self.board['id'],'items':self.a['id']},409),
                ({'format':'csv-view','revision':9,'board':self.board['id'],'items':self.other['id']},409),
                ({'format':'csv','revision':9,'board':self.board['id'],'items':self.a['id']},400),
            ]:
                with self.subTest(params=params), self.assertRaises(HTTPError) as caught:
                    request(**params)
                self.assertEqual(caught.exception.code,code)
                caught.exception.close()
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
        self.assertEqual(self.path.read_bytes(),self.before)
