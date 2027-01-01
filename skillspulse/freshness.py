"""Explicit source publication check; no data import, no auto-activation, no question logging."""
from __future__ import annotations
import datetime as dt,hashlib,os,re,secrets,tempfile,threading
from pathlib import Path
from .evidence import canonical
from .insights import strict_json
from .leases import FileLease,LeaseBusy,state_base
from .refresh import schedule
from .discovery import probe_due,EXPECTED
from .query_cache import SnapshotChanged

FORMAT='skillspulse-source-check';VERSION=1;MAX_BYTES=32*1024
STATUSES={'not_due','publication_candidate','heading_not_confirmed','heading_found_no_download','access_blocked','not_found','network_unavailable','network_or_response_unavailable'}
HASH=re.compile(r'[a-f0-9]{64}');STAMP=re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00')
class FreshnessUnavailable(RuntimeError):pass

def today_utc():return dt.datetime.now(dt.timezone.utc).date()
def stamp():return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def snapshot_digest(releases):return hashlib.sha256(canonical(sorted((r['release_id'],r['sha256'],r['published'],r['last']) for r in releases))).hexdigest()

def source_summary(data):
    return [{'release_id':r['release_id'],'dataset':r['dataset'],'title':r['title'],'published':r['published'],'period_from':r['first'],'period_to':r['last'],'observations':r['observations'],'missing':r['missing'],'source_url':r['source_url'],'source_sha256':r['sha256'],'active':r['active']} for r in data['releases'] if r['active']]

class SourceFreshness:
    def __init__(self,path=None,changed=lambda:False,clock=None,reader=None):
        self.path=Path(path) if path is not None else state_base()/'source-check-v1.json';self.changed=changed;self.clock=clock or today_utc;self.reader=reader;self.csrf=secrets.token_urlsafe(32);self._lock=threading.RLock();self._running=False;self._failed=False
    def _read(self):
        if self.path.is_symlink():raise FreshnessUnavailable('source-check record is unsafe')
        if not self.path.exists():return None
        try:
            if not self.path.is_file() or self.path.stat().st_size>MAX_BYTES:raise ValueError('invalid source check size')
            r=strict_json(self.path.read_bytes())
            if not isinstance(r,dict) or set(r)!={'format','version','snapshot_id','checked_utc','calendar_as_of_utc','results'} or r['format']!=FORMAT or type(r['version']) is not int or r['version']!=VERSION or not isinstance(r['snapshot_id'],str) or not HASH.fullmatch(r['snapshot_id']) or not isinstance(r['checked_utc'],str) or not STAMP.fullmatch(r['checked_utc']):raise ValueError('invalid source check metadata')
            dt.datetime.fromisoformat(r['checked_utc']);as_of=dt.date.fromisoformat(r['calendar_as_of_utc']);cal={x['dataset']:x for x in schedule(as_of)};seen=set()
            if not isinstance(r['results'],list) or len(r['results'])!=len(cal):raise ValueError('invalid source result count')
            for x in r['results']:
                if not isinstance(x,dict) or set(x)!={'dataset','period','planned','discovery','candidate_count'} or not isinstance(x['dataset'],str) or x['dataset'] not in cal or x['dataset'] in seen:raise ValueError('invalid source result identity')
                exp=cal[x['dataset']]
                if x['period']!=exp['period'] or x['planned']!=exp['planned'] or x['discovery'] not in STATUSES or type(x['candidate_count']) is not int or not 0<=x['candidate_count']<=12:raise ValueError('invalid result fields')
                if (x['discovery']=='not_due')!=(exp['status']!='check_publisher') or (x['candidate_count']>0)!=(x['discovery']=='publication_candidate'):raise ValueError('inconsistent discovery result')
                seen.add(x['dataset'])
            return r
        except (ValueError,UnicodeError,OSError,TypeError,KeyError) as e:raise FreshnessUnavailable('source check record damaged; preserve it for recovery') from e
    def _save(self,record):
        data=canonical(record);self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if len(data)>MAX_BYTES or self.path.is_symlink():raise FreshnessUnavailable('source-check record invalid')
        with FileLease(self.path.with_suffix('.lock')):
            self._read() # Preserve invalid existing record instead of silently overwriting.
            fd,name=tempfile.mkstemp(prefix='.skillspulse-source-check-',suffix='.tmp',dir=self.path.parent)
            try:
                with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
                if self.changed():raise SnapshotChanged('database changed before freshness commit')
                os.replace(name,self.path)
            finally:
                if os.path.exists(name):os.unlink(name)
    def _check_data(self,snapshot_id,as_of):
        cal=schedule(as_of);out=probe_due(cal,self.reader)
        return {'format':FORMAT,'version':VERSION,'snapshot_id':snapshot_id,'checked_utc':stamp(),'calendar_as_of_utc':as_of.isoformat(),'results':[{'dataset':x['dataset'],'period':x['period'],'planned':x['planned'],'discovery':x['discovery'],'candidate_count':len(x['candidate_links'])} for x in out]}
    def view(self,data,include_token=True):
        with self._lock:
            active=source_summary(data);sid=snapshot_digest([r for r in data['releases'] if r['active']]);date=self.clock();record=None
            try:
                prior=self._read()
                if prior and dt.date.fromisoformat(prior['calendar_as_of_utc'])>date:raise FreshnessUnavailable('source-check record postdates current calendar')
                if prior and prior['snapshot_id']==sid:record=prior;state='checked'
                elif prior:state='previous_snapshot'
                else:state='not_checked'
            except FreshnessUnavailable:state='record_invalid'
            if self._running:state='checking'
            elif self._failed and state!='record_invalid':state='check_failed'
            calendar=[x|{'candidate_page':EXPECTED[x['dataset']][0]} for x in schedule(date)]
            result={'snapshot_id':sid,'latest_included_period':max((r['period_to'] for r in active),default=None),'latest_publication_date':max((r['published'] for r in active),default=None),'calendar_as_of_utc':date.isoformat(),'calendar_verified_on':'2027-01-01','releases':active,'calendar':calendar,'check_state':state,'last_check':record,'automatically_activated':False,'note':'Quarterly reviewed snapshots only; not live data. Metadata check is advisory, and candidate publication is not import or proof of data quality. MBIE monthly products are not included. No new values are activated by this check.'}
            if include_token:result['csrf']=self.csrf
            return result
    def check(self,data):
        with self._lock:
            if self._running:return 202,self.view(data)
            prior=self._read() # Invalid record cannot be overwritten.
            sid=snapshot_digest([r for r in data['releases'] if r['active']]);date=self.clock();self._failed=False
            if prior and dt.date.fromisoformat(prior['calendar_as_of_utc'])>date:raise FreshnessUnavailable('source-check record postdates current calendar')
            if not any(x['status']=='check_publisher' for x in schedule(date)):
                try:self._save(self._check_data(sid,date))
                except (OSError,LeaseBusy) as e:raise FreshnessUnavailable('source check record unavailable') from e
                return 200,self.view(data)
            self._running=True
            def worker():
                try:
                    value=self._check_data(sid,date)
                    with self._lock:self._save(value)
                except Exception:
                    with self._lock:self._failed=True
                finally:
                    with self._lock:self._running=False
            threading.Thread(target=worker,daemon=True,name='skillspulse-source-metadata').start()
            return 202,self.view(data)

def diagnostics_export(version,data,freshness,runtime):
    # Public aggregate metadata and in-memory metrics only. Not a dump of paths, logs, questions, workspaces or secrets.
    return {'format':'skillspulse-safe-diagnostics','version':version,'generated_utc':stamp(),'scope':'local aggregate diagnostics; excludes user board, raw questions, tokens, system paths, IP and ports','integrity':{'ok':data['ok'],'database_integrity':data['database_integrity'],'foreign_key_errors':data['foreign_key_errors'],'active_mapping_errors':data['active_mapping_errors'],'series':data['series'],'observations':data['observations'],'suppressed_missing':data['missing'],'active_releases':data['active_releases'],'check_scope':'Structural SQLite audit; raw and deep reconciliation is separate operator workflow.'},'freshness':freshness.view(data,include_token=False),'runtime':runtime,'operator_note':'Do not modify active data while application is running. Stage a reviewed source candidate; review the exact diff and SHA receipt; explicitly activate or rollback with preserved backup. Exports do not include user data or credentials.'}
