"""Explicit local decision snapshots. Only bounded official series references persist.

No raw questions, model prompts, arbitrary notes, credentials or calculated values
are persisted. Every display/export derives from the exact pinned publication again.
"""
from __future__ import annotations
import datetime as dt,hashlib,hmac,json,os,re,secrets,tempfile,threading
from pathlib import Path
from .compare import compare
from .evidence import canonical,decorate
from .insights import strict_json
from .leases import FileLease,LeaseBusy,state_base
from .query_cache import list_releases,trend,SnapshotChanged
from .questions import answer,source_data

MAX_ITEMS=40; MAX_BACKUP=64*1024
FORMAT='skillspulse-workspace'; VERSION=1
IDENT=re.compile(r'[A-Za-z0-9._-]{1,100}'); PERIOD=re.compile(r'\d{4}-Q[1-4]'); HASH=re.compile(r'[0-9a-f]{64}')
class WorkspaceConflict(ValueError):pass
class WorkspaceUnavailable(RuntimeError):pass

def sha(v):return hashlib.sha256(canonical(v)).hexdigest()
def integer(v):return type(v) is int and 0<=v<=2**53-1

def valid_ref(ref):
    if not isinstance(ref,dict) or set(ref)!={'kind','release','series','period'}:raise ValueError('invalid item reference')
    series=ref['series'];kind=ref['kind']
    if not isinstance(ref['release'],str) or not IDENT.fullmatch(ref['release']) or not isinstance(ref['period'],str) or not PERIOD.fullmatch(ref['period']):raise ValueError('invalid official reference')
    if kind not in ('observation','comparison') or not isinstance(series,list) or not all(isinstance(s,str) and IDENT.fullmatch(s) for s in series) or len(set(series))!=len(series):raise ValueError('invalid series reference')
    if kind=='observation' and len(series)!=1 or kind=='comparison' and not 2<=len(series)<=6:raise ValueError('unsupported reference cardinality')
    return ref

def freeze(db,ref):
    """Stable source identity omits retrieval timestamp, which may differ on clean rebuild."""
    ref=valid_ref(ref);rid=ref['release'];period=ref['period'];ids=ref['series']
    release=next((r for r in list_releases(db) if r['id']==rid),None)
    if not release:raise LookupError('pinned release unavailable')
    s=source_data(release);s.pop('retrieved',None)
    first=trend(db,rid,ids[0])['series']
    if ref['kind']=='comparison':
        result=compare(db,rid,ids,period)
        if period not in result['available_periods']:raise ValueError('no common published quarter')
        rows=result['rows'];warn_en=result['warning_en'];warn_zh=result['warning_zh']
    else:
        obs=next((o for o in trend(db,rid,ids[0])['observations'] if o['period']==period),None)
        if obs is None:raise LookupError('pinned observation unavailable')
        rows=[{'id':first['id'],'label':first['dimensions'].get(first['grp'],first['label']),'value':obs['value'],'status':obs['status'],'caveat':first['caveat']}]
        warn_en='Exact published observation. Missing is not zero. Do not infer individual pay, vacancy count or forecast.'
        warn_zh='确切已发布观测值。缺失并非零，不推断个人薪酬、职位空缺数量或未来趋势。'
    for row in rows:
        t=trend(db,rid,row['id']);obs=next((o for o in t['observations'] if o['period']==period),None)
        row['raw']=obs['raw'] if obs is not None else None
        row['source_locator']=t['series']['dimensions'].get('source_locator')
    return {'kind':ref['kind'],'period':period,'metric':first['metric'],'group':first['grp'],'unit':first['unit'],'adjustment':first['adjustment'],'rows':rows,'source':s,'warning_en':warn_en,'warning_zh':warn_zh}

def make_item(db,ref):
    evidence=freeze(db,ref);return {'id':sha(ref)[:32],'ref':ref,'digest':sha(evidence),'created_at':dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}

def validate_item(item):
    if not isinstance(item,dict) or set(item)!={'id','ref','digest','created_at'}:raise ValueError('invalid item')
    ref=valid_ref(item['ref'])
    if item['id']!=sha(ref)[:32] or not isinstance(item['digest'],str) or not HASH.fullmatch(item['digest']):raise ValueError('invalid item identity or digest')
    if not isinstance(item['created_at'],str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00',item['created_at']):raise ValueError('invalid timestamp')
    dt.datetime.fromisoformat(item['created_at']);return item

def validate_document(doc,backup=False):
    keys={'format','version','items'} if backup else {'format','version','revision','items'}
    if not isinstance(doc,dict) or set(doc)!=keys or doc['format']!=FORMAT or type(doc['version']) is not int or doc['version']!=VERSION or not isinstance(doc['items'],list) or len(doc['items'])>MAX_ITEMS or not backup and not integer(doc['revision']):raise ValueError('invalid workspace document')
    ids=set()
    for item in doc['items']:
        validate_item(item)
        if item['id'] in ids:raise ValueError('duplicate item identity')
        ids.add(item['id'])
    return doc

def empty():return {'format':FORMAT,'version':VERSION,'revision':0,'items':[]}

class Workspace:
    def __init__(self,db,path=None,changed=lambda:False):
        self.db=Path(db);self.path=Path(path) if path is not None else state_base()/'workspace-v1.json';self.changed=changed;self._lock=threading.RLock();self.csrf=secrets.token_urlsafe(32)
    def _load(self):
        if self.path.is_symlink():raise WorkspaceUnavailable('workspace file is unsafe')
        if not self.path.exists():return empty()
        try:
            if not self.path.is_file() or self.path.stat().st_size>MAX_BACKUP:raise ValueError('invalid file size')
            return validate_document(strict_json(self.path.read_bytes()))
        except (ValueError,UnicodeError,OSError) as e:raise WorkspaceUnavailable('workspace file is damaged; preserve it for recovery') from e
    def _save(self,doc):
        body=canonical(validate_document(doc));self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if len(body)>MAX_BACKUP:raise WorkspaceConflict('workspace capacity reached')
        fd,temp=tempfile.mkstemp(prefix='.skillspulse-workspace-',suffix='.tmp',dir=self.path.parent)
        try:
            with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
            if self.changed():raise SnapshotChanged('snapshot changed before commit')
            os.replace(temp,self.path)
        finally:
            if os.path.exists(temp):os.unlink(temp)
    def _verify(self,item):
        try:
            e=freeze(self.db,item['ref']);ok=hmac.compare_digest(item['digest'],sha(e))
            return dict(item,verified=ok,evidence=e if ok else None,problem=None if ok else 'digest_mismatch')
        except (LookupError,ValueError):return dict(item,verified=False,evidence=None,problem='source_unavailable')
    def _view(self,doc):
        return {'revision':doc['revision'],'items':[self._verify(i) for i in doc['items']],'max_items':MAX_ITEMS,'csrf':self.csrf}
    def view(self):
        with self._lock:return self._view(self._load())
    def _new_answer(self,body):
        q=body['question'];receipt=body['display_digest']
        if not isinstance(q,str) or not 1<=len(q.strip())<=400 or not isinstance(receipt,str) or not HASH.fullmatch(receipt):raise ValueError('invalid displayed answer')
        a=decorate(answer(self.db,q))
        if not hmac.compare_digest(a['evidence_digest'],receipt):raise WorkspaceConflict('displayed answer changed')
        if a['status'] not in ('ok','missing') or a['observation'] is None or a['selection'] is None:raise ValueError('no published observation')
        s=a['selection'];return make_item(self.db,{'kind':'observation','release':s['release_id'],'series':[s['series_id']],'period':a['observation']['period']})
    def _new_comparison(self,body):
        ref=valid_ref({'kind':'comparison','release':body['release'],'series':body['series'],'period':body['period']});receipt=body['display_digest']
        if not isinstance(receipt,str) or not HASH.fullmatch(receipt):raise ValueError('invalid displayed comparison')
        result=decorate(compare(self.db,ref['release'],ref['series'],ref['period']))
        if not hmac.compare_digest(result['evidence_digest'],receipt):raise WorkspaceConflict('displayed comparison changed')
        return make_item(self.db,ref)
    def mutate(self,body):
        if not isinstance(body,dict) or not isinstance(body.get('action'),str) or not integer(body.get('revision')):raise ValueError('invalid operation')
        action=body['action'];keys={'save_answer':{'question','display_digest'},'save_compare':{'release','series','period','display_digest'},'remove':{'id'},'import':{'backup'}}
        if action not in keys or set(body)!=keys[action]|{'action','revision'}:raise ValueError('invalid operation fields')
        try:
            with self._lock,FileLease(self.path.with_suffix('.lock')):
                d=self._load()
                if body['revision']!=d['revision']:raise WorkspaceConflict('workspace changed in another window')
                previous=canonical(d);existing={i['id']:i for i in d['items']}
                if action=='remove':
                    if not isinstance(body['id'],str) or body['id'] not in existing:raise ValueError('unknown item')
                    d['items']=[i for i in d['items'] if i['id']!=body['id']]
                else:
                    if action=='import':
                        added=validate_document(body['backup'],True)['items']
                        if any(not self._verify(i)['verified'] for i in added):raise WorkspaceConflict('backup evidence does not match the pinned source')
                    else:added=[self._new_answer(body) if action=='save_answer' else self._new_comparison(body)]
                    for item in added:
                        if item['id'] in existing:
                            if existing[item['id']]['digest']!=item['digest']:raise WorkspaceConflict('existing reference has a different evidence digest')
                        else:d['items'].append(item);existing[item['id']]=item
                    if len(d['items'])>MAX_ITEMS:raise WorkspaceConflict('workspace capacity reached')
                if self.changed():raise SnapshotChanged('snapshot changed before commit')
                result=self._view(d)
                if canonical(d)!=previous:
                    d['revision']+=1;self._save(d);result['revision']=d['revision']
                return result
        except (LeaseBusy,OSError) as e:raise WorkspaceUnavailable('workspace unavailable; retry when other operations complete') from e
    def export(self,format,revision):
        with self._lock:
            d=self._load()
            if not integer(revision) or revision!=d['revision']:raise WorkspaceConflict('workspace changed before export')
            if format=='json':return canonical({'format':FORMAT,'version':VERSION,'items':d['items']})
            if format!='md':raise ValueError('unsupported format')
            parts=['# SkillsPulse NZ — Decision workspace evidence','',f"Saved board revision: {d['revision']}", 'Independent official aggregate statistical exploration. No forecasts or individual salaries.','Saved items are reverified against the exact original release; unresolved items contain no asserted numeric values.','']
            for idx,item in enumerate(self._view(d)['items'],1):
                e=item['evidence'];ref=item['ref'];parts.extend([f'## {idx}. '+(e['metric'] if e else 'Unverified saved reference'),f"Saved: {item['created_at']}",f"Original quarter: {ref['period']}",f"Evidence SHA-256: {item['digest']}"])
                if not e:
                    parts.extend(['**Not reverified against the available local database.**',f"Original release: {ref['release']}",f"Original series: {', '.join(ref['series'])}",'']);continue
                s=e['source'];parts.extend([f"Measurement: {e['group']} · {e['unit']} · {e['adjustment']}", f"Release: {s['title']} ({s['id']})",f"Published: {s['published']}",f"Source: {s['source_url']}",f"Source file SHA-256: {s['sha256']}",f"Licence: {s['licence_url']}",s['attribution'],'','| Scope | Value | Source status | Series ID |','|---|---:|---|---|'])
                def esc(x):return str(x).replace('|',r'\|').replace('\n',' ')
                for row in e['rows']:parts.append('| '+' | '.join(map(esc,[row['label'],row['value'] if row['value'] is not None else 'Unavailable',row['status'],row['id']]))+' |')
                parts.extend(['',e['warning_en'],e['warning_zh']]);parts.extend([f"- {r['id']}: {r['caveat']}"+(f" ({r['source_locator']})" if r['source_locator'] else '') for r in e['rows']]);parts.append('')
            return ('\n'.join(parts)+'\n').encode('utf-8')
