from __future__ import annotations
import argparse,csv,io,json,hmac,os,re,secrets,socket,sqlite3,threading,time,urllib.parse
from dataclasses import dataclass,field
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .query_cache import list_releases,catalog,trend,snapshot_signature,SnapshotChanged
from .questions import answer,make_report
from .insights import LocalModel,insight,strict_json
from .compare import compare,comparison_csv,compare_change,comparison_change_csv
from .quality import audit
from .refresh import schedule
from .overview import overview
from .evidence import decorate,digest,proof,check_proof
from .leases import FileLease,db_lease_path
from .workspace import WorkspaceConflict,WorkspaceUnavailable
from .workspace_catalog import WorkspaceCatalog,MAX_CATALOG
from .freshness import SourceFreshness,FreshnessUnavailable,diagnostics_export
from .watch import WatchCatalog
from .recovery import Recovery,MAX_RECOVERY
from .decision_brief import trend_window_csv,trend_window_html
from .preferences import PreferencesStore
from .occupation_service import OccupationService,OccupationUnavailable,OccupationConflict
from .occupation_context import context as occupation_context,export as context_export
from .startup import MAIN_ASSETS,require_assets
ROOT=Path(__file__).resolve().parents[1]; STATIC=ROOT/'static'

@dataclass(frozen=True)
class DesktopControl:
    instance:str
    token:str=field(repr=False)

def configure_listener(server,platform=None):
    # Windows SO_REUSEADDR permits overlapping binds and can route traffic to a different process.
    # Exclusivity must be set on the listener before bind; never combine with address/port reuse.
    if (platform or os.name)=='nt':
        server.allow_reuse_address=False;server.allow_reuse_port=False
        exclusive=getattr(socket,'SO_EXCLUSIVEADDRUSE',None)
        if exclusive is None:raise RuntimeError('Windows exclusive listener unavailable')
        server.socket.setsockopt(socket.SOL_SOCKET,exclusive,1)

class LocalServer(ThreadingHTTPServer):
    daemon_threads=False
    block_on_close=True
    request_queue_size=32
    def __init__(self,address,handler,lease,workers=24):
        self.lease=lease;self._slots=threading.BoundedSemaphore(workers);self._metrics_lock=threading.Lock();self._workers=workers;self._active=0;self._completed=0;self._shed=0;self._started=time.monotonic();self._elapsed=0.0;self._status={}
        super().__init__(address,handler)
    def server_bind(self):
        configure_listener(self);super().server_bind()
    def get_request(self):
        conn,address=super().get_request();conn.settimeout(5);return conn,address
    def process_request(self,request,address):
        if not self._slots.acquire(blocking=False):
            with self._metrics_lock:self._shed+=1
            try:request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\nRetry-After: 2\r\n\r\n')
            except OSError:pass
            self.shutdown_request(request);return
        with self._metrics_lock:self._active+=1
        try:super().process_request(request,address)
        except Exception:
            with self._metrics_lock:self._active-=1
            self._slots.release();raise
    def process_request_thread(self,request,address):
        started=time.monotonic()
        try:super().process_request_thread(request,address)
        finally:
            with self._metrics_lock:self._active-=1;self._completed+=1;self._elapsed+=time.monotonic()-started
            self._slots.release()
    def record_status(self,code):
        with self._metrics_lock:self._status[str(code)]=self._status.get(str(code),0)+1
    def diagnostics(self):
        with self._metrics_lock:return {'uptime_seconds':round(time.monotonic()-self._started,2),'max_workers':self._workers,'active_connections':self._active,'completed_connections':self._completed,'overload_rejections':self._shed,'mean_connection_ms':round(self._elapsed*1000/self._completed,2) if self._completed else None,'http_status_counts':dict(self._status)}
    def server_close(self):
        try:super().server_close()
        finally:self.lease.release()

def create_server(db_path,host='127.0.0.1',port=8765,model=None,control=None,workers=24,workspace_path=None,legacy_workspace_path=None,freshness_path=None,freshness_clock=None,freshness_reader=None,watch_path=None,preferences_path=None):
    db_path=Path(db_path).resolve()
    if not db_path.is_file():raise FileNotFoundError('Database missing; run python -m skillspulse.import_data')
    require_assets(STATIC,MAIN_ASSETS)
    if host not in {'127.0.0.1','localhost'}:raise ValueError('Server is IPv4 loopback only')
    if not 1<=workers<=64:raise ValueError('invalid request limit')
    if control is not None and (not re.fullmatch(r'[a-f0-9]{32}',control.instance) or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}',control.token)):raise ValueError('invalid desktop control identity')
    report_key=secrets.token_bytes(32)
    baseline_signature=None;memo_lock=threading.RLock();memo={}
    def changed():
        try:return baseline_signature!=snapshot_signature(db_path)
        except OSError:return True
    def memo_public(name,compute):
        with memo_lock:
            if changed():raise SnapshotChanged('database changed; stop and review before restart')
            if name not in memo:
                value=compute()
                if changed():raise SnapshotChanged('database changed during read')
                memo[name]=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':'))
            payload=memo[name]
        return json.loads(payload)

    workspace=WorkspaceCatalog(db_path,workspace_path,legacy_workspace_path,changed)
    if freshness_path is None and workspace_path is not None:freshness_path=Path(workspace_path).parent/'source-check-v1.json'
    freshness=SourceFreshness(freshness_path,changed,freshness_clock,freshness_reader)
    if watch_path is None and workspace_path is not None:watch_path=Path(workspace_path).parent/'watch-v1.json'
    watches=WatchCatalog(db_path,watch_path,workspace.view,changed)
    recovery=Recovery(workspace,watches,changed)
    if preferences_path is None and workspace_path is not None:preferences_path=Path(workspace_path).parent/'preferences-v1.json'
    preferences=PreferencesStore(preferences_path)
    occupation=OccupationService(db_path)

    class Handler(BaseHTTPRequestHandler):
        server_version='SkillsPulse/0.23'
        def log_message(self,fmt,*args): pass
        def send_content(self,code,body,mime,headers=None):
            # A local instance is one approved snapshot. Refuse a changed file instead of serving stale cached statistics.
            if code==200 and self.path.startswith('/api/') and not self.path.startswith(('/api/desktop/','/api/health')) and changed():
                code=503;body=b'{"error":"database snapshot changed; stop and verify before restarting"}';mime='application/json; charset=utf-8';headers=None
            if code==200 and self.path.startswith('/api/occupation/') and occupation.changed():
                code=503;body=b'{"error":"occupation reference data missing or changed; use verified release"}';mime='application/json; charset=utf-8';headers=None
            self.server.record_status(code);self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'")
            for k,v in (headers or {}).items():self.send_header(k,v)
            self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError,TimeoutError):pass
        def data(self,body,code=200): self.send_content(code,json.dumps(body,ensure_ascii=False,allow_nan=False).encode(),'application/json; charset=utf-8')
        def valid_host(self):
            if len(self.headers.get_all('Host',[]))!=1:return False
            host=self.headers.get('Host','').lower()
            port=self.server.server_address[1]
            return host in {f'127.0.0.1:{port}',f'localhost:{port}'} or (port==80 and host in {'localhost','127.0.0.1'})
        def cross_origin(self):
            origins=self.headers.get_all('Origin',[])
            return len(origins)>1 or bool(origins and origins[0]!='http://'+self.headers.get('Host','')) or self.headers.get('Sec-Fetch-Site') not in {None,'same-origin','none'}
        def desktop_authorized(self):
            auth=self.headers.get_all('Authorization',[])
            return control is not None and len(auth)==1 and hmac.compare_digest(auth[0].encode('utf-8'),('Bearer '+control.token).encode('utf-8'))

        def do_GET(self):
            # Only local Host; no cross-origin access/SSRF or path traversal. Host without port allowed.
            if not self.valid_host():return self.data({'error':'invalid host'},400)
            if len(self.path)>8192:return self.data({'error':'request too long'},414)
            if self.cross_origin():return self.data({'error':'cross-origin request denied'},403)
            try:
                url=urllib.parse.urlsplit(self.path);path=url.path
                if url.scheme or url.netloc or not path.startswith('/') or url.fragment:raise ValueError('invalid request path')
                if path.startswith('/api/') and not path.startswith(('/api/desktop/','/api/health')) and changed():return self.data({'error':'database snapshot changed; stop and verify before restarting'},503)
                # Python 3.10's strict parser raises on an empty query string; an absent
                # query means no parameters. Nonempty queries remain strictly validated.
                params=urllib.parse.parse_qs(url.query,strict_parsing=True,keep_blank_values=True,max_num_fields=5 if path=='/api/compare-change-csv' else 4) if url.query else {}
                if any(len(v)!=1 for v in params.values()):raise ValueError('duplicate parameter')
                if path=='/api/desktop/ping':
                    if params or not self.desktop_authorized():return self.data({'error':'desktop authorization required'},403)
                    return self.data({'app':'SkillsPulseNZ','protocol':1,'instance':control.instance,'version':'0.23','model':model is not None})
                if path in {'/api/question','/api/report'}:
                    allowed=({'q'},) if path=='/api/question' else ({'q'},{'q','digest'},{'q','digest','focus','proof'})
                    if set(params) not in allowed or not params['q'][0] or len(params['q'][0])>400:raise ValueError('one bounded question required')
                    result=decorate(answer(db_path,params['q'][0]))
                    if path=='/api/question':return self.data(result)
                    if 'digest' in params and (not re.fullmatch(r'[a-f0-9]{64}',params['digest'][0]) or not hmac.compare_digest(params['digest'][0],result['evidence_digest'])):return self.data({'error':'stale evidence, rerun question'},409)
                    if not result.get('source'):return self.data({'error':'no source evidence for a report'},400)
                    report=make_report(result)+'\nEvidence snapshot SHA-256: '+result['evidence_digest']+'\n'
                    if 'focus' in params:
                        try:fact,mode=check_proof(report_key,result,params['focus'][0],params['proof'][0])
                        except ValueError:return self.data({'error':'stale or invalid evidence focus, rerun question'},409)
                        report+='\n## Evidence focus\nMode: '+mode+' (session-verified choice; source values determined by the statistical database)\n\n'+fact['message_en']+'\n\n'+fact['message_zh']+'\n'
                    return self.send_content(200,report.encode('utf-8'),'text/markdown; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-statistical-report.md"'})
                if path=='/api/health':
                    if params:raise ValueError('unexpected parameter')
                    result={'version':'0.23','loopback_only':True,'database_ready':not changed() and bool(list_releases(db_path)),'model_configured':model is not None,'diagnostics':self.server.diagnostics(),'retention':'aggregate in-memory process metrics only; no questions, addresses, tokens or persistent usage logs'}
                    return self.data(result,200 if result['database_ready'] else 503)
                if path=='/api/preferences':
                    if params:raise ValueError('unexpected preferences parameters')
                    return self.data(preferences.view())
                if path=='/api/recovery':
                    if params:raise ValueError('unexpected recovery parameters')
                    return self.data(recovery.view())
                if path=='/api/recovery/export':
                    tokens=self.headers.get_all('X-SkillsPulse-Recovery-CSRF',[])
                    if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),recovery.csrf.encode('utf-8')):return self.data({'error':'recovery session authorization required'},403)
                    if set(params)!={'format','digest'} or params['format'][0] not in {'json','html','csv'}:raise ValueError('exact combined display receipt required')
                    fmt=params['format'][0];mime={'json':'application/json; charset=utf-8','html':'text/html; charset=utf-8','csv':'text/csv; charset=utf-8'}[fmt]
                    filename={'json':'skillspulse-combined-backup.json','html':'skillspulse-combined-brief.html','csv':'skillspulse-combined-evidence.csv'}[fmt]
                    return self.send_content(200,recovery.export(fmt,params['digest'][0]),mime,{'Content-Disposition':'attachment; filename="'+filename+'"'})
                if path=='/api/watch':
                    if params:raise ValueError('unexpected watch parameters')
                    return self.data(watches.view())
                if path=='/api/watch/export':
                    tokens=self.headers.get_all('X-SkillsPulse-Watch',[])
                    if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),watches.csrf.encode('utf-8')):return self.data({'error':'watch session authorization required'},403)
                    if set(params)!={'revision','digest'} or not params['revision'][0].isdigit():raise ValueError('exact displayed watch evidence required')
                    return self.send_content(200,watches.export(int(params['revision'][0]),params['digest'][0]),'text/markdown; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-threshold-brief.md"'})
                if path in {'/api/workspace','/api/workspace/export'}:
                    if path=='/api/workspace':
                        if params:raise ValueError('unexpected parameter')
                        return self.data(workspace.view())
                    if params.get('format')==['csv-view']:
                        if set(params)!={'format','revision','board','items'} or not re.fullmatch(r'[0-9]{1,16}',params['revision'][0]):raise ValueError('exact current-view export selection required')
                        payload=workspace.export('csv-view',int(params['revision'][0]),params['board'][0],params['items'][0].split(','))
                        return self.send_content(200,payload,'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-workspace-view.csv"'})
                    if set(params) not in ({'format','revision'},{'format','revision','board'}) or params['format'][0] not in {'json','json-all','md','csv','html'} or not re.fullmatch(r'[0-9]{1,16}',params['revision'][0]):raise ValueError('workspace export format or revision')
                    fmt=params['format'][0];payload=workspace.export(fmt,int(params['revision'][0]),params.get('board',[None])[0]);mime={'json':'application/json; charset=utf-8','json-all':'application/json; charset=utf-8','md':'text/markdown; charset=utf-8','csv':'text/csv; charset=utf-8','html':'text/html; charset=utf-8'}[fmt];filename='skillspulse-workspaces.json' if fmt=='json-all' else 'skillspulse-workspace.'+fmt
                    return self.send_content(200,payload,mime,{'Content-Disposition':'attachment; filename="'+filename+'"'})
                if path in {'/api/freshness','/api/diagnostics-export'}:
                    if params:raise ValueError('unexpected parameter')
                    quality=memo_public('quality',lambda:audit(db_path))
                    if path=='/api/freshness':return self.data(freshness.view(quality))
                    result=diagnostics_export('0.23',quality,freshness,self.server.diagnostics())
                    return self.send_content(200,json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2).encode(),'application/json; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-safe-diagnostics.json"'})
                if path=='/api/overview':
                    if params:raise ValueError('unexpected parameter')
                    return self.data(memo_public('overview',lambda:overview(db_path)))
                if path=='/api/release-calendar':
                    if params:raise ValueError('unexpected parameter')
                    return self.data(schedule(freshness.clock()))
                if path=='/api/model':
                    if params:raise ValueError('unexpected parameter')
                    return self.data({'configured':model is not None,'mode':'optional_local_evidence_focus','model':model.name if model is not None else None})
                if path=='/api/quality':
                    if params:raise ValueError('unexpected parameter')
                    return self.data(memo_public('quality',lambda:audit(db_path)))
                if path in {'/api/compare-change','/api/compare-change-csv'}:
                    required={'release','series','start','end'}|({'digest'} if path=='/api/compare-change-csv' else set())
                    if set(params)!=required:raise ValueError('exact series and two quarters required; CSV also requires displayed digest')
                    result=decorate(compare_change(db_path,params['release'][0],params['series'][0].split(','),params['start'][0],params['end'][0]))
                    if path=='/api/compare-change':return self.data(result)
                    expected=params['digest'][0]
                    if not re.fullmatch(r'[a-f0-9]{64}',expected) or not hmac.compare_digest(expected,result['evidence_digest']):return self.data({'error':'displayed quarter changes changed; rerun'},409)
                    return self.send_content(200,comparison_change_csv(result),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-quarter-changes.csv"'})
                if path in {'/api/compare','/api/compare-csv'}:
                    allowed=({'release','series'},{'release','series','period'})
                    if path=='/api/compare-csv':allowed+=({'release','series','period','digest'},)
                    if set(params) not in allowed or 'digest' in params and not params['period'][0]:raise ValueError('release and series required; verified export also requires the resolved quarter')
                    result=decorate(compare(db_path,params['release'][0],params['series'][0].split(','),params.get('period',[None])[0] or None))
                    if path=='/api/compare':return self.data(result)
                    expected=params.get('digest',[None])[0]
                    if expected is not None and (not re.fullmatch(r'[a-f0-9]{64}',expected) or not hmac.compare_digest(expected,result['evidence_digest'])):return self.data({'error':'comparison displayed evidence changed; rerun comparison'},409)
                    return self.send_content(200,comparison_csv(result,expected is not None),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-comparison.csv"'})
                if path=='/api/releases':
                    if params:raise ValueError('unexpected parameter')
                    return self.data(list_releases(db_path))
                if path.startswith('/api/occupation/'):
                    if path in {'/api/occupation/context','/api/occupation/context-html','/api/occupation/context-csv'}:
                        fmt=path.rsplit('-',1)[-1] if path!='/api/occupation/context' else None
                        if set(params)!={'region','occupation','peer'}|({'digest'} if fmt else set()):raise ValueError('exact context parameters required')
                        result=occupation_context(db_path,occupation,params['region'][0],params['occupation'][0],params['peer'][0])
                        if not fmt:return self.data(result)
                        mime='text/csv; charset=utf-8' if fmt=='csv' else 'text/html; charset=utf-8'
                        return self.send_content(200,context_export(result,params['digest'][0],fmt),mime,{'Content-Disposition':'attachment; filename="skillspulse-workforce-brief.'+fmt+'"'})
                    if path=='/api/occupation/catalog':
                        if params:raise ValueError('occupation catalogue takes no parameters')
                        return self.data(occupation.catalog())
                    if path in {'/api/occupation/profile','/api/occupation/profile-csv','/api/occupation/compare','/api/occupation/compare-csv'}:
                        iscsv=path.endswith('-csv');iscompare=path.startswith('/api/occupation/compare')
                        fields={'mode','fixed','selected'} if iscompare else {'region','occupation'}
                        if set(params)!=fields|({'digest'} if iscsv else set()):raise ValueError('exact occupation profile parameters required')
                        result=occupation.compare(params['mode'][0],params['fixed'][0],params['selected'][0].split(',')) if iscompare else occupation.profile(params['region'][0],params['occupation'][0])
                        if not iscsv:return self.data(result)
                        return self.send_content(200,occupation.export(result,params['digest'][0]),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-census-occupation.csv"'})
                    return self.data({'error':'unknown occupation reference operation'},404)
                if path=='/api/catalog':
                    if set(params)!={'release'} or not params['release'][0]:raise ValueError('release required')
                    return self.data(catalog(db_path,params['release'][0]))
                if path in {'/api/trend-window-csv','/api/trend-window-html'}:
                    if set(params)!={'release','series','start','end'}:raise ValueError('exact trend window required')
                    printable=path.endswith('-html');make=trend_window_html if printable else trend_window_csv
                    payload=make(db_path,*(params[k][0] for k in ('release','series','start','end')))
                    mime,filename=('text/html; charset=utf-8','skillspulse-trend-window.html') if printable else ('text/csv; charset=utf-8','skillspulse-trend-window.csv')
                    return self.send_content(200,payload,mime,{'Content-Disposition':'attachment; filename="'+filename+'"'})
                if path in {'/api/trend','/api/download'}:
                    if set(params)!={'release','series'} or not all(v[0] for v in params.values()):raise ValueError('release and series required')
                    result=trend(db_path,params['release'][0],params['series'][0])
                    if path=='/api/trend':return self.data(result)
                    release=next(x for x in list_releases(db_path) if x['id']==params['release'][0]); s=result['series']; buf=io.StringIO(newline=''); writer=csv.writer(buf)
                    writer.writerow(['release','series','label','period','value','unit','adjustment','status','raw_value','source_url','download_url','source_sha256','licence','attribution'])
                    for o in result['observations']:
                        writer.writerow([release['title'],s['id'],s['label'],o['period'],o['value'] if o['value'] is not None else '',s['unit'],s['adjustment'],o['status'],o['raw'],release['source_url'],release['download_url'],release['sha256'],release['licence_url'],release['attribution']])
                    return self.send_content(200,buf.getvalue().encode('utf-8-sig'),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-series.csv"'})
                if path in {'/','/index.html','/app.js','/style.css','/workspace.js','/freshness.js','/watch.js','/preferences.js','/recovery.js','/analyst.js','/guided.js','/navigation.js','/coverage.js','/occupation.js','/occupation-context.js'} and not params:
                    name={'/':'index.html'}.get(path,path[1:]); mime={'index.html':'text/html; charset=utf-8','app.js':'application/javascript; charset=utf-8','workspace.js':'application/javascript; charset=utf-8','freshness.js':'application/javascript; charset=utf-8','watch.js':'application/javascript; charset=utf-8','preferences.js':'application/javascript; charset=utf-8','recovery.js':'application/javascript; charset=utf-8','analyst.js':'application/javascript; charset=utf-8','guided.js':'application/javascript; charset=utf-8','navigation.js':'application/javascript; charset=utf-8','coverage.js':'application/javascript; charset=utf-8','occupation.js':'application/javascript; charset=utf-8','occupation-context.js':'application/javascript; charset=utf-8','style.css':'text/css; charset=utf-8'}[name]
                    try:body=(STATIC/name).read_bytes()
                    except OSError:return self.data({'error':'application asset unavailable; restore complete verified package'},503)
                    if not body:return self.data({'error':'application asset unavailable; restore complete verified package'},503)
                    return self.send_content(200,body,mime)
                return self.data({'error':'not found'},404)
            except OccupationConflict:return self.data({'error':'displayed occupation evidence changed; review again'},409)
            except OccupationUnavailable:return self.data({'error':'occupation reference data unavailable or changed; use verified release'},503)
            except WorkspaceConflict:return self.data({'error':'workspace changed before export; reload'},409)
            except WorkspaceUnavailable:return self.data({'error':'workspace unavailable; preserve existing file and retry'},503)
            except FreshnessUnavailable:return self.data({'error':'source check record unavailable; preserve existing file and retry'},503)
            except ValueError:return self.data({'error':'invalid query'},400)
            except LookupError:return self.data({'error':'series or release not found'},404)
            except (sqlite3.Error,SnapshotChanged):return self.data({'error':'data store unavailable or snapshot changed'},503)
        def do_POST(self):
            if not self.valid_host():return self.data({'error':'invalid host'},400)
            if self.cross_origin():return self.data({'error':'cross-origin request denied'},403)
            if self.path=='/api/desktop/shutdown':
                if not self.desktop_authorized() or self.headers.get('Transfer-Encoding') or self.headers.get_all('Content-Length',['0'])!=['0']:return self.data({'error':'desktop authorization required'},403)
                self.data({'stopping':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
            if self.path not in {'/api/insight','/api/workspace','/api/freshness/check','/api/watch','/api/preferences','/api/recovery'}:return self.data({'error':'read only'},405)
            is_workspace=self.path=='/api/workspace';is_freshness=self.path=='/api/freshness/check';is_watch=self.path=='/api/watch';is_preferences=self.path=='/api/preferences'
            if is_preferences:
                tokens=self.headers.get_all('X-SkillsPulse-Preferences',[])
                if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),preferences.csrf.encode('utf-8')):return self.data({'error':'preferences session authorization required'},403)
            is_recovery=self.path=='/api/recovery'
            if is_recovery:
                tokens=self.headers.get_all('X-SkillsPulse-Recovery-CSRF',[])
                if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),recovery.csrf.encode('utf-8')):return self.data({'error':'recovery session authorization required'},403)
            if is_watch:
                tokens=self.headers.get_all('X-SkillsPulse-Watch',[])
                if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),watches.csrf.encode('utf-8')):return self.data({'error':'watch session authorization required'},403)
            if is_freshness:
                tokens=self.headers.get_all('X-SkillsPulse-Freshness',[])
                if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),freshness.csrf.encode('utf-8')):return self.data({'error':'freshness session authorization required'},403)
            if is_workspace:
                tokens=self.headers.get_all('X-SkillsPulse-Workspace',[])
                if len(tokens)!=1 or not hmac.compare_digest(tokens[0].encode('utf-8'),workspace.csrf.encode('utf-8')):return self.data({'error':'workspace session authorization required'},403)
            if changed():return self.data({'error':'database snapshot changed; stop and verify before restarting'},503)
            if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json':return self.data({'error':'JSON body required'},415)
            try:
                if len(self.headers.get_all('Content-Length',[]))!=1:return self.data({'error':'one Content-Length required'},400)
                n=int(self.headers.get('Content-Length','0'))
                if not 1<=n<=(2*MAX_RECOVERY+8192 if is_recovery else 2*MAX_CATALOG+8192 if is_workspace else 4096):return self.data({'error':'invalid body length'},413)
                self.connection.settimeout(5)
                body=strict_json(self.rfile.read(n))
                if is_recovery:return self.data(recovery.mutate(body))
                if is_workspace:return self.data(workspace.mutate(body))
                if is_watch:return self.data(watches.mutate(body))
                if is_preferences:return self.data(preferences.mutate(body))
                if is_freshness:
                    if body!={'action':'check'}:return self.data({'error':'one bounded source check action required'},400)
                    code,result=freshness.check(memo_public('quality',lambda:audit(db_path)));return self.data(result,code)
                if not isinstance(body,dict) or set(body)!={'question'} or not isinstance(body['question'],str) or not 1<=len(body['question'].strip())<=400:return self.data({'error':'one bounded question required'},400)
                result=insight(db_path,body['question'],model);result['answer']=decorate(result['answer']);result['report_proof']=proof(report_key,result['answer']['evidence_digest'],result['focus'],result['mode']) if result['focus'] is not None else None
                return self.data(result)
            except WorkspaceConflict:return self.data({'error':'workspace changed, full, or evidence mismatch; reload before retry'},409)
            except WorkspaceUnavailable:return self.data({'error':'workspace unavailable; preserve existing file and retry'},503)
            except FreshnessUnavailable:return self.data({'error':'source check record unavailable; preserve existing file and retry'},503)
            except (ValueError,UnicodeError,TimeoutError,LookupError):return self.data({'error':'invalid JSON request'},400)
            except (sqlite3.Error,SnapshotChanged):return self.data({'error':'data store unavailable or snapshot changed'},503)

    lease=FileLease(db_lease_path(db_path)).acquire()
    try:
        baseline_signature=snapshot_signature(db_path)
        recovery.startup()
        return LocalServer((host,port),Handler,lease,workers)
    except Exception:lease.release();raise

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--port',type=int,default=8765);a=p.parse_args();server=create_server(a.db,port=a.port,model=LocalModel.from_env())
    print(f'SkillsPulse NZ: http://127.0.0.1:{server.server_address[1]}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
