"""Explicit local threshold reviews against active, already approved official data; no network or background task."""
from __future__ import annotations
import datetime as dt,hmac,math,os,re,tempfile,threading,secrets
from pathlib import Path
from .evidence import canonical
from .insights import strict_json
from .leases import FileLease,LeaseBusy,state_base
from .query_cache import list_releases,trend,snapshot_signature,SnapshotChanged
from .workspace import freeze,valid_ref,sha,HASH,integer,WorkspaceConflict,WorkspaceUnavailable
from .workspace_catalog import timestamp_ok,esc_md
FORMAT='skillspulse-watch';VERSION=1;MAX_RULES=24;MAX_BYTES=64*1024
OPS={'at_or_above','at_or_below'}
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def empty():return {'format':FORMAT,'version':VERSION,'revision':0,'rules':[]}
def validate(rule):
 if not isinstance(rule,dict) or set(rule)!={'id','ref','baseline_digest','operator','threshold','created_at'}:raise ValueError('invalid watch rule')
 ref=valid_ref(rule['ref'])
 if ref['kind']!='observation' or not isinstance(rule['operator'],str) or rule['operator'] not in OPS or type(rule['threshold']) not in (int,float) or abs(rule['threshold'])>1e12 or not math.isfinite(rule['threshold']) or not isinstance(rule['baseline_digest'],str) or not HASH.fullmatch(rule['baseline_digest']) or not timestamp_ok(rule['created_at']):raise ValueError('invalid bounded watch threshold')
 if rule['id']!=sha({k:rule[k] for k in ('ref','baseline_digest','operator','threshold')})[:32]:raise ValueError('invalid watch identity')
 return rule
def document(doc):
 if not isinstance(doc,dict) or set(doc)!={'format','version','revision','rules'} or doc['format']!=FORMAT or type(doc['version']) is not int or doc['version']!=VERSION or not integer(doc['revision']) or not isinstance(doc['rules'],list) or len(doc['rules'])>MAX_RULES:raise ValueError('invalid watch catalog')
 ids=set()
 for r in doc['rules']:
  validate(r)
  if r['id'] in ids:raise ValueError('duplicate watch')
  ids.add(r['id'])
 return doc
def same_measure(a,b):
 # Source locator is provenance, not measurement identity; all remaining dimensions/topics and units must agree.
 keys=('id','metric','grp','unit','adjustment','label','caveat')
 dims=lambda s:{k:v for k,v in s['dimensions'].items() if k!='source_locator'}
 return all(a[k]==b[k] for k in keys) and dims(a)==dims(b)
def public_point(e):
 row=e['rows'][0]
 return {'period':e['period'],'value':row['value'],'status':row['status'],'label':row['label'],'metric':e['metric'],'unit':e['unit'],'adjustment':e['adjustment'],'release':e['source']['id'],'published':e['source']['published'],'source_url':e['source']['source_url'],'source_title':e['source']['title'],'licence_url':e['source']['licence_url'],'attribution':e['source']['attribution'],'source_sha256':e['source']['sha256'],'evidence_sha256':sha(e),'warning_en':e['warning_en'],'warning_zh':e['warning_zh']}
def evaluate(db,rule):
 result={'state':'unverified','baseline':None,'latest':None,'comparison':'Compared only with the latest reviewed active observation; no live feed, forecasts or background notifications.'}
 ref=rule['ref'];rid=ref['release'];sid=ref['series'][0]
 try:
  e=freeze(db,ref)
  if not hmac.compare_digest(sha(e),rule['baseline_digest']):return result
  base=public_point(e);result['baseline']=base
  if base['value'] is None:return result|{'state':'baseline_missing'}
  releases=list_releases(db);old=next(r for r in releases if r['id']==rid);active=[r for r in releases if r['dataset']==old['dataset'] and r['active']]
  if len(active)!=1:return result|{'state':'source_unavailable'}
  active_rid=active[0]['id'];a=trend(db,rid,sid);b=trend(db,active_rid,sid)
  if not same_measure(a['series'],b['series']):return result|{'state':'incompatible'}
  # Never substitute older/nearest numerical cells for the latest reviewed record. Missing remains missing.
  if not b['observations']:return result|{'state':'source_unavailable'}
  latest=b['observations'][-1]['period'];target=freeze(db,{'kind':'observation','release':active_rid,'series':[sid],'period':latest});point=public_point(target);result['latest']=point
  if latest<=ref['period']:return result|{'state':'no_newer'}
  if point['value'] is None:return result|{'state':'latest_missing'}
  meets=lambda n:n>=rule['threshold'] if rule['operator']=='at_or_above' else n<=rule['threshold']
  if not meets(point['value']):return result|{'state':'not_met'}
  return result|{'state':'already_met' if meets(base['value']) else 'crossed'}
 except (LookupError,ValueError,KeyError,StopIteration):return result|{'state':'source_unavailable'}
class WatchCatalog:
 def __init__(self,db,path=None,board_view=None,changed=lambda:False):
  self.db=Path(db);self.path=Path(path) if path is not None else state_base()/'watch-v1.json';self.board_view=board_view;self.changed=changed;self.lock=threading.RLock();self.csrf=secrets.token_urlsafe(32);self.cached=None
 def _load(self):
  if hasattr(self,"recovery_guard"):self.recovery_guard()
  try:
   if self.path.is_symlink():raise ValueError('unsafe watch path')
   if not self.path.exists():return empty()
   if not self.path.is_file() or self.path.stat().st_size>MAX_BYTES:raise ValueError('invalid watch size')
   return document(strict_json(self.path.read_bytes()))
  except (OSError,ValueError,UnicodeError) as e:raise WorkspaceUnavailable('local watch file damaged; preserve it before recovery') from e
 def _save(self,doc):
  body=canonical(document(doc))
  if len(body)>MAX_BYTES or self.path.is_symlink():raise WorkspaceConflict('watch capacity or path invalid')
  self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);fd,name=tempfile.mkstemp(prefix='.skillspulse-watch-',suffix='.tmp',dir=self.path.parent)
  try:
   with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
   if self.changed():raise SnapshotChanged('source changed before watch commit')
   os.replace(name,self.path)
  finally:
   if os.path.exists(name):os.unlink(name)
 def _view(self,doc):
  # One in-memory view per exact on-disk watch catalog and immutable source epoch.
  # The file is still reloaded/validated every read; returned copies cannot poison the cache.
  signature=snapshot_signature(self.db);key=(sha(doc),signature)
  if self.changed():raise SnapshotChanged('snapshot changed before watch evaluation')
  if self.cached is None or self.cached[0]!=key:
   items=[{'id':r['id'],'rule':r,'evaluation':evaluate(self.db,r)} for r in doc['rules']]
   view={'revision':doc['revision'],'watches':items,'max_rules':MAX_RULES,'scope':'local reviewed snapshots only; refresh explicitly, no background service or external notifications'}
   if self.changed() or snapshot_signature(self.db)!=signature:raise SnapshotChanged('snapshot changed during watch evaluation')
   self.cached=(key,canonical(view|{'display_digest':sha(view),'csrf':self.csrf}))
  return strict_json(self.cached[1])
 def view(self):
  with self.lock:return self._view(self._load())
 def mutate(self,body):
  if not isinstance(body,dict) or not integer(body.get('revision')):raise ValueError('invalid watch operation')
  action=body.get('action');fields={'create':{'board_revision','board_id','item_id','operator','threshold'},'remove':{'id'}}
  if not isinstance(action,str) or action not in fields or set(body)!=fields[action]|{'action','revision'}:raise ValueError('invalid watch fields')
  try:
   with self.lock,FileLease(self.path.with_suffix('.lock')):
    doc=self._load()
    if doc['revision']!=body['revision']:raise WorkspaceConflict('watch list changed; refresh')
    if action=='remove':
     if body['id'] not in {r['id'] for r in doc['rules']}:raise ValueError('unknown watch')
     doc['rules']=[r for r in doc['rules'] if r['id']!=body['id']]
    else:
     board=self.board_view()
     if board['revision']!=body['board_revision'] or board['active_id']!=body['board_id'] or board['migration_required']:raise WorkspaceConflict('saved board changed or needs migration')
     item=next((x for x in board['items'] if x['id']==body['item_id'] and x['verified'] and x['ref']['kind']=='observation'),None)
     if item is None:raise ValueError('choose a verified saved observation')
     if not isinstance(body['operator'],str) or body['operator'] not in OPS or type(body['threshold']) not in (int,float) or abs(body['threshold'])>1e12 or not math.isfinite(body['threshold']):raise ValueError('invalid threshold')
     r={'ref':item['ref'],'baseline_digest':item['digest'],'operator':body['operator'],'threshold':body['threshold']}
     r=r|{'id':sha(r)[:32],'created_at':stamp()};validate(r)
     evaluation=evaluate(self.db,r)
     if evaluation['baseline'] is None or evaluation['baseline']['value'] is None:raise ValueError('numeric baseline required')
     if any(x['id']==r['id'] for x in doc['rules']):raise WorkspaceConflict('watch already exists')
     if len(doc['rules'])>=MAX_RULES:raise WorkspaceConflict('watch capacity reached')
     doc['rules'].append(r)
    doc['revision']+=1;result=self._view(doc);self._save(doc);return result
  except (LeaseBusy,OSError) as e:raise WorkspaceUnavailable('watch file busy; retry safely') from e
 def export(self,revision,digest):
  with self.lock:
   view=self._view(self._load())
   if not integer(revision) or view['revision']!=revision or not isinstance(digest,str) or not HASH.fullmatch(digest) or not hmac.compare_digest(digest,view['display_digest']):raise WorkspaceConflict('watch evidence changed; refresh before export')
   lines=['# SkillsPulse NZ — Reviewed threshold brief','',view['scope'],f"Revision: {revision}",f"Display evidence SHA-256: {digest}",'Threshold crossing describes the baseline versus latest reviewed observation, not intervening periods or a forecast. Conditions already met at baseline do not constitute a new crossing.','']
   for w in view['watches']:
    r,e=w['rule'],w['evaluation'];lines.extend([f"## {w['id']}",f"Rule: {r['operator']} {r['threshold']} (original source units)",f"Status: {e['state']}",f"Rule created UTC: {r['created_at']}",f"Exact baseline release: {r['ref']['release']} · series: {r['ref']['series'][0]} · quarter: {r['ref']['period']}",f"Baseline reference SHA-256: {r['baseline_digest']}"])
    for name in ('baseline','latest'):
     point=e[name]
     if not point:lines.append(f"{name}: unavailable");continue
     lines.extend([f"{name}: {esc_md(point['label'])} · {point['period']} · {point['value'] if point['value'] is not None else 'Unavailable'} {esc_md(point['unit'])} · {esc_md(point['status'])}",f"Measurement: {esc_md(point['metric'])} · {esc_md(point['adjustment'])} · {esc_md(point['unit'])}",f"Published: {point['published']} · release: {point['release']}",esc_md(point['warning_en']),f"Official source: {point['source_title']} · {point['source_url']}",f"Licence: {point['licence_url']}",esc_md(point['attribution']),f"Source SHA-256: {point['source_sha256']}",f"Evidence SHA-256: {point['evidence_sha256']}"])
    if e['state']=='no_newer':lines.append('No later comparable quarter is included in this local snapshot; this does not establish that the publisher has not released newer data.')
    lines.append('')
   return ('\n'.join(lines)+'\n').encode('utf-8')
