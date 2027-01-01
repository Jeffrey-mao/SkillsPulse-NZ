"""Separate local maintenance console. No arbitrary paths, network imports, or automatic activation."""
from __future__ import annotations
import argparse,datetime,hmac,json,re,secrets,sqlite3,threading,webbrowser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from .import_data import ROOT,file_sha
from .db import connect
from .leases import FileLease,LeaseBusy,db_lease_path,state_base,fingerprint
from .refresh import stage,schedule
from .review import prepare_review,write_review,read_review,activate_reviewed,rollback_reviewed
from .insights import strict_json
from .server import LocalServer
from .desktop import write_state,notify
from .startup import StartupFailure,MAINTENANCE_ASSETS,require_assets

ID=re.compile(r'[a-f0-9]{24}\Z')
DIGEST=re.compile(r'[a-f0-9]{64}\Z')
STATIC=ROOT/'static'
LIMIT=40
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')

class Maintenance:
 def __init__(self,db,raw):
  self.db=Path(db).absolute();self.raw=Path(raw).absolute()
  if self.db.is_symlink() or not self.db.is_file() or self.raw.is_symlink() or not self.raw.is_dir():raise ValueError('invalid fixed target or raw folder')
  self.db=self.db.resolve();self.raw=self.raw.resolve()
  self.lock=threading.Lock();self.stopping=False
  self.directory=self.db.parent/('.maintenance-'+fingerprint(self.db))
  if self.directory.is_symlink():raise ValueError('managed directory cannot be a symlink')
  self.directory.mkdir(exist_ok=True,mode=0o700)
 def _file(self,identifier,kind):
  if not isinstance(identifier,str) or not ID.fullmatch(identifier) or kind not in {'candidate','backup'}:raise ValueError('invalid managed snapshot identifier')
  # Activation must stay in the target DB directory. Files are identified only by random server-issued IDs.
  path=self.db.parent/(f'.maintenance-{fingerprint(self.db)}-{kind}-{identifier}.sqlite3')
  if path.is_symlink():raise ValueError('managed snapshot symlink refused')
  return path
 def _list(self,kind):
  prefix=f'.maintenance-{fingerprint(self.db)}-{kind}-'
  result=[]
  for p in sorted(self.db.parent.glob(prefix+'*.sqlite3')):
   i=p.name.removeprefix(prefix).removesuffix('.sqlite3')
   if ID.fullmatch(i) and not p.is_symlink() and p.is_file():
    st=p.stat();result.append((st.st_mtime_ns,i,{'id':i,'kind':kind,'bytes':st.st_size,'created_utc':datetime.datetime.fromtimestamp(st.st_mtime,datetime.timezone.utc).isoformat(timespec='seconds')}))
  return [row for _,_,row in sorted(result)]
 def _capacity(self):
  if len(self._list('candidate'))+len(self._list('backup'))>=LIMIT:raise ValueError('managed snapshot limit reached; retain backups and consult the operator guide')
 def _busy(self):
  try:
   with FileLease(db_lease_path(self.db)):return False
  except LeaseBusy:return True
 def status(self):
  busy=False;current_sha=None;current=None;readable=None;date=datetime.datetime.now(datetime.timezone.utc).date()
  try:
   with FileLease(db_lease_path(self.db)):
    current_sha=file_sha(self.db)
    try:
     # A stopped-target read only, not a claim of deep source reconciliation or freshness.
     with connect(self.db,read_only=True) as c:
      row=c.execute('SELECT count(DISTINCT a.dataset),max(r.published),max(o.period) FROM active a JOIN releases r ON r.id=a.release_id LEFT JOIN observations o ON o.release_id=r.id').fetchone()
      current={'active_releases':row[0],'latest_publication_date':row[1],'latest_included_period':row[2]};readable=True
    except sqlite3.Error:readable=False
  except LeaseBusy:busy=True
  return {'target_busy':busy,'target_sha256':current_sha,'current_readable':readable,'current_snapshot':current,'calendar_as_of_utc':date.isoformat(),'candidates':self._list('candidate'),'backups':self._list('backup'),'calendar':schedule(date),'network_download':False,'automatic_activation':False,'limit':LIMIT}
 def stage(self):
  with self.lock:
   if self.stopping:raise LeaseBusy('maintenance is stopping')
   self._capacity();identifier=secrets.token_hex(12);path=self._file(identifier,'candidate')
   # Hold target lease for the entire staging operation, not merely a preflight.
   with FileLease(db_lease_path(self.db)):
    result=stage(self.db,path,self.raw,False)
   return {'id':identifier,'active_unchanged':True,'series':result['audit']['series'],'observations':result['audit']['observations'],'active_releases':result['audit']['active_releases']}
 def review(self,identifier,purpose):
  if purpose not in {'activate','rollback'}:raise ValueError('invalid purpose')
  kind='candidate' if purpose=='activate' else 'backup';source=self._file(identifier,kind)
  with self.lock:
   if self.stopping:raise LeaseBusy('maintenance is stopping')
   receipt=prepare_review(self.db,source,self.raw,purpose)
   # New review can supersede the active in-memory approval but never destroy old receipt evidence.
   attempt=secrets.token_hex(12);reviewpath=self.directory/(attempt+'-receipt.json')
   if self.directory.is_symlink():raise ValueError('managed directory symlink refused')
   if len(list(self.directory.glob('*-receipt.json')))>=LIMIT*4:raise ValueError('receipt limit reached; consult operator guide')
   write_review(reviewpath,receipt)
   # The explicit apply requires this exact receipt and digest, held in server RAM. Restart requires re-review.
   self._pending=(identifier,purpose,receipt['review_sha256'],reviewpath)
   return {'id':identifier,'purpose':purpose,'receipt':receipt,'confirmation_required':purpose.upper()}
 def cancel(self,identifier,purpose,digest):
  with self.lock:
   if self.stopping:raise LeaseBusy('maintenance is stopping')
   pending=getattr(self,'_pending',None)
   if pending is None or pending[:3]!=(identifier,purpose,digest):raise ValueError('review not current')
   self._pending=None
   return {'cancelled':True}
 def apply(self,identifier,purpose,digest,confirm):
  if purpose not in {'activate','rollback'} or confirm!=purpose.upper() or not isinstance(digest,str) or not DIGEST.fullmatch(digest):raise ValueError('explicit exact reviewed confirmation required')
  source=self._file(identifier,'candidate' if purpose=='activate' else 'backup')
  with self.lock:
   if self.stopping:raise LeaseBusy('maintenance is stopping')
   pending=getattr(self,'_pending',None)
   if pending is None or pending[:3]!=(identifier,purpose,digest):raise ValueError('review this exact snapshot in this session before confirming')
   self._capacity();receipt=read_review(pending[3])
   if not hmac.compare_digest(receipt.get('review_sha256',''),digest):raise ValueError('receipt changed; review again')
   backup_id=secrets.token_hex(12);backup=self._file(backup_id,'backup')
   operation=activate_reviewed if purpose=='activate' else rollback_reviewed
   result=operation(self.db,source,self.raw,backup,receipt)
   self._pending=None
   return {'completed':True,'purpose':purpose,'backup_id':backup_id,'active_sha256':result['active_sha256'],'preserved_current_sha256':result['preserved_current_sha256'],'candidate_source_preserved':result['candidate_source_preserved'],'review_sha256':digest}

def make_server(maintenance,token):
 if not isinstance(token,str) or not DIGEST.fullmatch(token):raise ValueError('invalid console token')
 require_assets(STATIC,MAINTENANCE_ASSETS)
 class Handler(BaseHTTPRequestHandler):
  server_version='SkillsPulseMaintenance/0.23'
  def log_message(self,*args):pass
  def response(self,code,body,mime='application/json; charset=utf-8',download=False):
   if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False,allow_nan=False).encode()
   self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'; object-src 'none'")
   if download:self.send_header('Content-Disposition','attachment; filename="skillspulse-review.json"')
   self.end_headers()
   try:self.wfile.write(body)
   except (OSError,TimeoutError):pass
  def allowed(self,post=False,auth=True):
   hosts=self.headers.get_all('Host',[]);origin='http://127.0.0.1:'+str(self.server.server_port)
   if hosts!=[origin.removeprefix('http://')]:self.response(400,{'error':'invalid local host'});return False
   origins=self.headers.get_all('Origin',[])
   if (post and origins!=[origin]) or (origins and origins!=[origin]) or self.headers.get('Sec-Fetch-Site') not in {None,'same-origin','none'}:
    self.response(403,{'error':'cross-origin denied'});return False
   bearer=self.headers.get_all('Authorization',[])
   if auth and (len(bearer)!=1 or not hmac.compare_digest(bearer[0].encode(),('Bearer '+token).encode())):self.response(403,{'error':'maintenance token required'});return False
   return True
  def do_GET(self):
   assets={'/':('maintenance.html','text/html; charset=utf-8'),'/maintenance.css':('maintenance.css','text/css; charset=utf-8'),'/maintenance.js':('maintenance.js','text/javascript; charset=utf-8')}
   try:
    if self.path in assets:
     if not self.allowed(auth=False):return
     file,mime=assets[self.path];return self.response(200,(STATIC/file).read_bytes(),mime)
    if not self.allowed():return
    if self.path=='/api/status':return self.response(200,maintenance.status())
    self.response(404,{'error':'unknown operation'})
   except (OSError,ValueError):self.response(503,{'error':'maintenance status unavailable'})
  def do_POST(self):
   if not self.allowed(post=True):return
   try:
    lengths=self.headers.get_all('Content-Length',[])
    if len(lengths)!=1 or not lengths[0].isdigit() or int(lengths[0])>4096 or self.headers.get_all('Content-Type',[])!=['application/json'] or self.headers.get('Transfer-Encoding') is not None:raise ValueError('invalid request body')
    data=strict_json(self.rfile.read(int(lengths[0])))
    if type(data) is not dict:raise ValueError('invalid body')
    path=self.path
    if path=='/api/stage' and not data:result=maintenance.stage()
    elif path=='/api/review' and set(data)=={'id','purpose'}:result=maintenance.review(data['id'],data['purpose'])
    elif path=='/api/cancel' and set(data)=={'id','purpose','digest'}:result=maintenance.cancel(data['id'],data['purpose'],data['digest'])
    elif path=='/api/apply' and set(data)=={'id','purpose','digest','confirm'}:result=maintenance.apply(data['id'],data['purpose'],data['digest'],data['confirm'])
    elif path=='/api/quit' and not data:
     if not maintenance.lock.acquire(blocking=False):raise LeaseBusy('maintenance operation running')
     try:maintenance.stopping=True;self.response(200,{'stopped':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
     finally:maintenance.lock.release()
    else:raise ValueError('invalid operation or arguments')
    self.response(200,result)
   except LeaseBusy:self.response(409,{'error':'The exact target or operation is busy. Stop SkillsPulse safely and retry.'})
   except (ValueError,TypeError,KeyError):self.response(400,{'error':'Operation refused. Check the current review, confirmation and managed snapshot.'})
   except (OSError,sqlite3.Error,RuntimeError):self.response(503,{'error':'Operation could not complete. Refresh status before retrying; preserve existing snapshots.'})
  def do_OPTIONS(self):self.response(405,{'error':'method refused'})
 lease=FileLease(state_base()/('maintenance-'+fingerprint(maintenance.db)+'.lock'));lease.acquire()
 try:return LocalServer(('127.0.0.1',0),Handler,lease,workers=8)
 except BaseException:lease.release();raise

def main(argv=None):
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');parser.add_argument('--raw',type=Path,default=ROOT/'data/raw');parser.add_argument('--no-browser',action='store_true');a=parser.parse_args(argv)
 server=None;record=None
 try:
  require_assets(STATIC,MAINTENANCE_ASSETS);maintenance=Maintenance(a.db,a.raw);token=secrets.token_hex(32);server=make_server(maintenance,token)
  directory=state_base()/('maintenance-session-'+fingerprint(maintenance.db));url=f'http://127.0.0.1:{server.server_port}'
  if directory.is_symlink():raise ValueError('local maintenance state directory is unsafe')
  write_state(directory,{'url':url,'token':token,'version':'0.23'});record=directory/'state.json'
  if not a.no_browser:
   try:opened=webbrowser.open(url+'#'+token)
   except Exception:opened=False
   if not opened:raise StartupFailure('browser_unavailable')
  server.serve_forever()
 except KeyboardInterrupt:pass
 except StartupFailure as error:
  if server is not None:server.server_close();server=None
  if record is not None:record.unlink(missing_ok=True);record=None
  notify('SkillsPulse NZ ['+error.code+'] '+str(error),silent=a.no_browser,error=True);return 1
 except (OSError,ValueError,RuntimeError,sqlite3.Error) as error:
  notify('无法打开本机维护控制台，请先关闭已打开的维护窗口并检查文件。 / Could not open maintenance. Close any existing maintenance console and verify local files.',silent=a.no_browser,error=True)
  return 1
 finally:
  if server is not None:server.server_close()
  if record is not None:record.unlink(missing_ok=True)
 return 0
if __name__=='__main__':raise SystemExit(main())
