"""Versioned multi-board local workspace. Old v1 remains untouched after explicit migration."""
from __future__ import annotations
import csv,datetime as dt,hashlib,html,hmac,io,os,re,secrets,tempfile,unicodedata
from pathlib import Path
from .evidence import canonical
from .insights import strict_json
from .leases import FileLease,LeaseBusy,state_base
from .query_cache import SnapshotChanged
from .workspace import Workspace,WorkspaceConflict,WorkspaceUnavailable,MAX_ITEMS,MAX_BACKUP,FORMAT,VERSION,HASH,integer,validate_document,validate_item

CATALOG_FORMAT='skillspulse-workspaces';CATALOG_VERSION=2;MAX_BOARDS=12;MAX_CATALOG=MAX_BOARDS*(MAX_BACKUP+1024)+4096
BOARD_ID=re.compile(r'[0-9a-f]{32}');STAMP=re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00')

def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def normalize_name(name):
    if not isinstance(name,str):raise ValueError('board name required')
    name=unicodedata.normalize('NFC',name.strip())
    if not 1<=len(name)<=60 or any(unicodedata.category(c).startswith('C') for c in name):raise ValueError('board name must be 1–60 printable characters')
    return name

def id_ok(x):return isinstance(x,str) and bool(BOARD_ID.fullmatch(x))
def timestamp_ok(x):
    if not isinstance(x,str) or not STAMP.fullmatch(x):return False
    try:dt.datetime.fromisoformat(x);return True
    except ValueError:return False

def new_board(name,board_id=None,items=None):return {'id':board_id or secrets.token_hex(16),'name':normalize_name(name),'created_at':now(),'items':list(items or [])}

def validate_board(board):
    if not isinstance(board,dict) or set(board)!={'id','name','created_at','items'} or not id_ok(board['id']) or normalize_name(board['name'])!=board['name'] or not timestamp_ok(board['created_at']):raise ValueError('invalid named workspace')
    validate_document({'format':FORMAT,'version':VERSION,'items':board['items']},True);return board

def validate_catalog(doc,backup=False):
    keys={'format','version','active_id','boards'} if backup else {'format','version','active_id','boards','revision','migration'}
    if not isinstance(doc,dict) or set(doc)!=keys or doc['format']!=CATALOG_FORMAT or type(doc['version']) is not int or doc['version']!=CATALOG_VERSION or not isinstance(doc['boards'],list) or not 1<=len(doc['boards'])<=MAX_BOARDS or not id_ok(doc['active_id']):raise ValueError('invalid workspace collection')
    ids=set();names=set()
    for board in doc['boards']:
        validate_board(board);key=board['name'].casefold()
        if board['id'] in ids or key in names:raise ValueError('duplicate board id/name')
        ids.add(board['id']);names.add(key)
    if doc['active_id'] not in ids:raise ValueError('missing selected board')
    if not backup:
        if not integer(doc['revision']):raise ValueError('invalid workspace revision')
        m=doc['migration']
        if m is not None and (not isinstance(m,dict) or set(m)!={'legacy_sha256','legacy_revision'} or not isinstance(m['legacy_sha256'],str) or not HASH.fullmatch(m['legacy_sha256']) or not integer(m['legacy_revision'])):raise ValueError('invalid migration record')
    return doc

def active(d):return next(b for b in d['boards'] if b['id']==d['active_id'])
def safe_cell(x):
    if x is None:return ''
    if type(x) in (int,float):return x
    x=str(x)
    # Prevent spreadsheet formula execution even if a local user gives a board a formula-like name.
    return "'"+x if x.lstrip().startswith(('=','+','-','@')) or x.startswith(('\t','\r','\n')) else x

def esc_md(x):return html.escape(str(x)).replace('|',r'\|').replace('\n',' ')

class WorkspaceCatalog(Workspace):
    def __init__(self,db,path=None,legacy_path=None,changed=lambda:False):
        path=Path(path) if path is not None else state_base()/'workspaces-v2.json'
        self.legacy_path=Path(legacy_path) if legacy_path is not None else path.parent/'workspace-v1.json'
        if path.resolve()==self.legacy_path.resolve():raise ValueError('v2 and legacy workspace must be independent')
        super().__init__(db,path,changed);self.default=new_board('My workspace')
    def _fresh(self):return {'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'revision':0,'active_id':self.default['id'],'boards':[dict(self.default,items=[])],'migration':None}
    def _read(self,path,limit):
        if path.is_symlink():raise WorkspaceUnavailable('workspace file is unsafe')
        if not path.is_file() or path.stat().st_size>limit:raise WorkspaceUnavailable('workspace document size invalid')
        return path.read_bytes()
    def _load(self):
        if hasattr(self,"recovery_guard"):self.recovery_guard()
        try:
            if self.path.is_symlink():raise WorkspaceUnavailable('workspace file is unsafe')
            if self.path.exists():return validate_catalog(strict_json(self._read(self.path,MAX_CATALOG))),None
            if self.legacy_path.is_symlink():raise WorkspaceUnavailable('legacy workspace file is unsafe')
            if not self.legacy_path.exists():return self._fresh(),None
            raw=self._read(self.legacy_path,MAX_BACKUP);legacy=validate_document(strict_json(raw));receipt=hashlib.sha256(raw).hexdigest()
            # Stable imported ID even across restart while migration is pending. Preserve every reference including unresolved ones.
            board=new_board('Original workspace',receipt[:32],legacy['items']);d={'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'revision':legacy['revision'],'active_id':board['id'],'boards':[board],'migration':None}
            return d,receipt
        except (ValueError,UnicodeError,OSError) as e:raise WorkspaceUnavailable('workspace file is damaged; preserve it for recovery') from e
    def _save(self,doc):
        body=canonical(validate_catalog(doc));self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if len(body)>MAX_CATALOG or self.path.is_symlink():raise WorkspaceConflict('workspace capacity or path invalid')
        fd,tmp=tempfile.mkstemp(prefix='.skillspulse-workspaces-',suffix='.tmp',dir=self.path.parent)
        try:
            with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
            if self.changed():raise SnapshotChanged('snapshot changed before commit')
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    def _view(self,d,legacy_digest=None):
        b=active(d)
        return {'revision':d['revision'],'active_id':b['id'],'active_name':b['name'],'boards':[{'id':x['id'],'name':x['name'],'count':len(x['items'])} for x in d['boards']],'items':[self._verify(i) for i in b['items']],'max_items':MAX_ITEMS,'max_boards':MAX_BOARDS,'migration_required':legacy_digest is not None,'legacy_digest':legacy_digest,'csrf':self.csrf}
    def view(self):
        with self._lock:d,r=self._load();return self._view(d,r)
    def _check_name(self,d,name,ignore=None):
        name=normalize_name(name)
        if any(b['name'].casefold()==name.casefold() and b['id']!=ignore for b in d['boards']):raise WorkspaceConflict('board name already exists')
        return name
    def _merge_items(self,board,added):
        existing={i['id']:i for i in board['items']}
        for item in added:
            if item['id'] in existing:
                if existing[item['id']]['digest']!=item['digest']:raise WorkspaceConflict('existing reference has a different evidence digest')
            else:board['items'].append(item);existing[item['id']]=item
        if len(board['items'])>MAX_ITEMS:raise WorkspaceConflict('workspace capacity reached')
    def _verify_import(self,items):
        if any(not self._verify(i)['verified'] for i in items):raise WorkspaceConflict('backup evidence does not match the pinned source')
    def _migrate(self,body):
        # Acquire legacy's writer lease while holding v2's lease so Phase5 cannot race the final read.
        with FileLease(self.legacy_path.with_suffix('.lock')):
            d,receipt=self._load()
            if receipt is None or not isinstance(body['legacy_digest'],str) or not hmac.compare_digest(receipt,body['legacy_digest']) or d['revision']!=body['revision']:raise WorkspaceConflict('legacy workspace changed or already migrated')
            d['migration']={'legacy_sha256':receipt,'legacy_revision':d['revision']};d['revision']+=1
            result=self._view(d);self._save(d);return result
    def mutate(self,body):
        if not isinstance(body,dict) or not isinstance(body.get('action'),str) or not integer(body.get('revision')):raise ValueError('invalid operation')
        action=body['action']
        if action=='import_file':
            if set(body)!={'action','revision','board_id','backup_text'} or not isinstance(body['backup_text'],str) or len(body['backup_text'].encode('utf-8'))>MAX_CATALOG:raise ValueError('invalid backup file')
            backup=strict_json(body['backup_text']);action='import_all' if isinstance(backup,dict) and backup.get('format')==CATALOG_FORMAT else 'import';body={'action':action,'revision':body['revision'],'board_id':body['board_id'],'backup':backup}
        keys={'save_answer':{'question','display_digest'},'save_compare':{'release','series','period','display_digest'},'remove':{'id'},'import':{'backup'},'import_all':{'backup'},'create_board':{'name'},'switch_board':{'board_id'},'rename_board':{'board_id','name'},'remove_board':{'board_id','confirm'},'migrate':{'legacy_digest'}}
        if action not in keys:raise ValueError('unknown operation')
        expected=keys[action]|{'action','revision'}
        # Older callers may omit board_id for an item operation with the exact catalog revision.
        if set(body)!=expected and not (action in {'save_answer','save_compare','remove','import','import_all'} and set(body)==expected|{'board_id'}):raise ValueError('invalid operation fields')
        try:
            with self._lock,FileLease(self.path.with_suffix('.lock')):
                if action=='migrate':return self._migrate(body)
                d,legacy=self._load()
                if legacy is not None:raise WorkspaceConflict('explicit legacy migration required')
                if body['revision']!=d['revision']:raise WorkspaceConflict('workspace changed in another window')
                previous=canonical(d);board=active(d);bid=body.get('board_id')
                if bid is not None and action!='switch_board' and not (id_ok(bid) and bid==board['id']):raise WorkspaceConflict('selected board changed')
                if action=='create_board':
                    if len(d['boards'])>=MAX_BOARDS:raise WorkspaceConflict('maximum workspaces reached')
                    new=new_board(self._check_name(d,body['name']));d['boards'].append(new);d['active_id']=new['id']
                elif action=='switch_board':
                    if not id_ok(bid) or not any(b['id']==bid for b in d['boards']):raise ValueError('unknown board')
                    d['active_id']=bid
                elif action=='rename_board':board['name']=self._check_name(d,body['name'],board['id'])
                elif action=='remove_board':
                    if len(d['boards'])<=1 or board['items'] or body['confirm']!=board['id']:raise WorkspaceConflict('only an explicitly confirmed empty non-last board may be removed')
                    d['boards']=[b for b in d['boards'] if b['id']!=board['id']];d['active_id']=d['boards'][0]['id']
                elif action=='remove':
                    if not isinstance(body['id'],str) or not any(i['id']==body['id'] for i in board['items']):raise ValueError('unknown item')
                    board['items']=[i for i in board['items'] if i['id']!=body['id']]
                elif action=='import_all':
                    imported=validate_catalog(body['backup'],True)
                    for ib in imported['boards']:self._verify_import(ib['items'])
                    for ib in imported['boards']:
                        match=next((b for b in d['boards'] if b['id']==ib['id']),None)
                        if match:
                            if match['name']!=ib['name']:raise WorkspaceConflict('same board has a different name; resolve before merge')
                            self._merge_items(match,ib['items'])
                        else:
                            self._check_name(d,ib['name']);d['boards'].append(ib)
                            if len(d['boards'])>MAX_BOARDS:raise WorkspaceConflict('maximum workspaces reached')
                else:
                    if action=='import':
                        added=validate_document(body['backup'],True)['items'];self._verify_import(added)
                    else:added=[self._new_answer(body) if action=='save_answer' else self._new_comparison(body)]
                    self._merge_items(board,added)
                if self.changed():raise SnapshotChanged('snapshot changed before commit')
                if canonical(d)!=previous:
                    d['revision']+=1;validate_catalog(d);result=self._view(d);self._save(d);return result
                return self._view(d)
        except (LeaseBusy,OSError) as e:raise WorkspaceUnavailable('workspace unavailable; retry when other operations complete') from e
    def export(self,format,revision,board_id=None):
        with self._lock:
            d,legacy=self._load();b=active(d)
            if not integer(revision) or revision!=d['revision'] or board_id is not None and board_id!=b['id']:raise WorkspaceConflict('workspace changed before export')
            if format=='json':return canonical({'format':FORMAT,'version':VERSION,'items':b['items']})
            if format=='json-all':return canonical({'format':CATALOG_FORMAT,'version':CATALOG_VERSION,'active_id':d['active_id'],'boards':d['boards']})
            rows=[self._verify(i) for i in b['items']]
            if format=='csv':return self._csv(b,rows)
            if format=='html':return self._html(b,rows,d['revision'])
            if format=='md':return self._markdown(b,rows,d['revision'])
            raise ValueError('unsupported export format')
    def _csv(self,board,items):
        cols=['workspace','board_id','item_id','kind','quarter','metric','group','scope','value','unit','adjustment','source_status','source_raw','release_id','release_title','published','source_url','source_sha256','evidence_sha256','licence','attribution','caveat','warning','evidence_state']
        out=io.StringIO(newline='');w=csv.writer(out);w.writerow(cols)
        for item in items:
            e=item['evidence'];r=item['ref'];base=[board['name'],board['id'],item['id'],r['kind'],r['period']]
            if e:
                s=e['source']
                for x in e['rows']:w.writerow(map(safe_cell,base+[e['metric'],e['group'],x['label'],x['value'],e['unit'],e['adjustment'],x['status'],x['raw'],s['id'],s['title'],s['published'],s['source_url'],s['sha256'],item['digest'],s['licence_url'],s['attribution'],x['caveat'],e['warning_en'],'verified']))
            else:w.writerow(map(safe_cell,base+[None,None,None,None,None,None,None,None,r['release'],None,None,None,None,item['digest'],None,None,None,'Original evidence not reverified','unverified']))
        return out.getvalue().encode('utf-8-sig')
    def _markdown(self,board,items,revision):
        parts=['# SkillsPulse NZ — Decision workspace evidence','',f'Workspace: {esc_md(board["name"])}',f'Saved board revision: {revision}','Independent official aggregate statistical exploration. No forecasts or individual salaries.','Saved items are reverified against the exact original release; unresolved items contain no asserted numeric values.','']
        for idx,item in enumerate(items,1):
            e=item['evidence'];r=item['ref'];parts.extend([f'## {idx}. '+(e['metric'] if e else 'Unverified saved reference'),f"Saved: {item['created_at']}",f"Original quarter: {r['period']}",f"Evidence SHA-256: {item['digest']}"])
            if not e:parts.extend(['**Not reverified against the available local database.**',f"Original release: {r['release']}",f"Original series: {', '.join(r['series'])}",'']);continue
            s=e['source'];parts.extend([f"Measurement: {e['group']} · {e['unit']} · {e['adjustment']}",f"Release: {s['title']} ({s['id']})",f"Published: {s['published']}",f"Source: {s['source_url']}",f"Source file SHA-256: {s['sha256']}",f"Licence: {s['licence_url']}",s['attribution'],'','| Scope | Value | Source status | Series ID |','|---|---:|---|---|'])
            for row in e['rows']:parts.append('| '+' | '.join(map(esc_md,[row['label'],row['value'] if row['value'] is not None else 'Unavailable',row['status'],row['id']]))+' |')
            parts.extend(['',e['warning_en'],e['warning_zh']]);parts.extend([f"- {r['id']}: {r['caveat']}"+(f" ({r['source_locator']})" if r['source_locator'] else '') for r in e['rows']]);parts.append('')
        return ('\n'.join(parts)+'\n').encode('utf-8')
    def _html(self,board,items,revision):
        h=lambda x:html.escape(str(x),quote=True)
        parts=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>SkillsPulse NZ decision brief</title><style>html{font:15px/1.55 system-ui,sans-serif;color:#15372d;background:#f3f8f5}body{max-width:960px;margin:24px auto;padding:24px;background:#fff}h1,h2{color:#104f3e}h1{margin:0}article{border-top:2px solid #a4cabb;margin-top:30px;padding-top:16px;break-inside:avoid}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:8px;border-bottom:1px solid #d4e1db;overflow-wrap:anywhere}th{background:#edf5f0}.meta{font-size:13px;overflow-wrap:anywhere}.disclaimer{background:#edf5f0;padding:16px}.bad{color:#8b2e15;font-weight:bold}@page{size:A4;margin:15mm}@media print{html,body{background:white;color:#000;margin:0;padding:0}body{max-width:none;font-size:11pt}article{break-inside:auto}h2{break-after:avoid}tr{break-inside:avoid}thead{display:table-header-group}}</style></head><body><header><p>SkillsPulse NZ · Offline evidence brief</p>',f'<h1>{h(board["name"])}</h1><p>Revision {revision} · {len(items)} saved evidence items</p></header><p class="disclaimer">Independent official aggregate statistical exploration. Use the original published source, not an estimated vacancy count, salary or forecast. Unverified items show no numerical values.</p><main>']
        for index,item in enumerate(items,1):
            e=item['evidence'];r=item['ref'];parts.append(f'<article><h2>{index}. {h(e["metric"] if e else "Unverified saved reference")}</h2><p>Original quarter: <strong>{h(r["period"])}</strong> · Saved: {h(item["created_at"])}</p>')
            if not e:parts.append(f'<p class="bad">Not reverified against available local database; no numeric values asserted.</p><p>Release: {h(r["release"])} · Series: {h(", ".join(r["series"]))}</p>')
            else:
                s=e['source'];parts.append(f'<p>{h(e["group"])} · {h(e["adjustment"])} · {h(e["unit"])}</p><table><thead><tr><th scope="col">Scope</th><th scope="col">Value</th><th scope="col">Source status</th><th scope="col">Series</th></tr></thead><tbody>')
                for x in e['rows']:parts.append(f'<tr><td>{h(x["label"])}</td><td>{h(x["value"] if x["value"] is not None else "Unavailable")}</td><td>{h(x["status"])}</td><td>{h(x["id"])}</td></tr>')
                parts.append(f'</tbody></table><p>{h(e["warning_en"])}</p><p lang="zh-CN">{h(e["warning_zh"])}</p><div class="meta"><p>Release: {h(s["title"])} ({h(s["id"])}) · Published {h(s["published"])}</p><p>Source: {h(s["source_url"])}</p><p>Source SHA-256: {h(s["sha256"])}</p><p>Licence: {h(s["licence_url"])} · {h(s["attribution"])}</p>')
                for x in e['rows']:parts.append(f'<p>{h(x["id"])}: {h(x["caveat"])} {h(x["source_locator"] or "")}</p>')
                parts.append('</div>')
            parts.append(f'<p class="meta">Evidence SHA-256: {h(item["digest"])}</p></article>')
        parts.append('</main><footer>Use the browser Print command to print or save as PDF. No external fonts, scripts or remote requests are required.</footer></body></html>')
        return ''.join(parts).encode('utf-8')
