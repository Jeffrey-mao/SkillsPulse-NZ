"""Portable single-user desktop entry: start/open/status/stop via OS lease + authenticated loopback."""
from __future__ import annotations
import argparse, datetime, errno, json, os, re, secrets, sqlite3, sys, tempfile, threading, time, urllib.request, webbrowser
from pathlib import Path
from contextlib import ExitStack
from .import_data import ROOT
from .server import create_server, DesktopControl
from .leases import FileLease, LeaseBusy, state_base, fingerprint
from .insights import NoRedirect,strict_json
from .quality import audit
from .local_ai import model_session
from .startup import StartupFailure, MESSAGES, MAIN_ASSETS, require_assets

VERSION='0.23'

def port_retryable(error,preferred_port,platform=None):
    if preferred_port==0:return False
    platform=platform or os.name
    if getattr(error,'errno',None)==errno.EADDRINUSE:return True
    # On Windows an exclusive loopback bind can report WSAEACCES (10013), not WSAEADDRINUSE (10048).
    # Only try another loopback port for those exact socket errors and only the preferred fixed port.
    return platform=='nt' and (getattr(error,'winerror',None) in {10013,10048} or getattr(error,'errno',None) in {10013,10048})

def log_event(directory,event,**fields):
    # Bounded private per-user lifecycle diagnostics. Never record URLs, paths, token, query, args or exception text.
    allowed={'state','preferred_port','actual_port','model','error_type','errno','winerror','failure_code'}
    record={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),'version':VERSION,'event':event}|{k:v for k,v in fields.items() if k in allowed and type(v) in (str,int,bool) and (not isinstance(v,str) or re.fullmatch(r'[A-Za-z0-9_-]{1,64}',v))}
    try:
        directory.mkdir(parents=True,exist_ok=True,mode=0o700);path=directory/'desktop.log';old=directory/'desktop.log.1'
        if path.is_symlink() or old.is_symlink():return
        if path.exists() and path.stat().st_size>=65536:os.replace(path,old)
        fd=os.open(path,os.O_CREAT|os.O_WRONLY|os.O_APPEND|getattr(os,'O_NOFOLLOW',0),0o600)
        with os.fdopen(fd,'a',encoding='utf-8') as f:f.write(json.dumps(record,ensure_ascii=True,separators=(',',':'))+'\n')
    except OSError:pass # Diagnostics must never stop the real app.

def error_fields(e):return {'error_type':type(e).__name__,'errno':getattr(e,'errno',None),'winerror':getattr(e,'winerror',None)}

def instance_dir(root,db):return state_base()/('desktop-'+fingerprint(root)+'-'+fingerprint(db))

def read_state(directory):
    p=directory/'state.json'
    try:
        with p.open('rb') as f:data=f.read(4097)
        if len(data)>4096:return None
        s=strict_json(data)
        if set(s)!={'instance','token','port','version'} or type(s['port']) is not int or not 1<=s['port']<=65535 or not re.fullmatch(r'[a-f0-9]{32}',s['instance']) or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}',s['token']) or s['version']!=VERSION:return None
        return s
    except (OSError,ValueError,TypeError):return None

def write_state(directory,s):
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd,name=tempfile.mkstemp(prefix='.state-',dir=directory);temp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(s,f);f.flush();os.fsync(f.fileno())
        os.replace(temp,directory/'state.json')
    finally:
        if temp.exists():temp.unlink()

def control_request(state,operation,timeout=2):
    base=f'http://127.0.0.1:{state["port"]}'
    if operation not in {'ping','shutdown'}:raise ValueError('unknown operation')
    req=urllib.request.Request(base+'/api/desktop/'+operation,data=b'' if operation=='shutdown' else None,headers={'Authorization':'Bearer '+state['token'],'Accept':'application/json'},method='POST' if operation=='shutdown' else 'GET')
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=timeout) as r:
        raw=r.read(4097)
        if len(raw)>4096:raise ValueError('unexpected desktop response')
        data=strict_json(raw)
    if operation=='ping' and (data.get('app')!='SkillsPulseNZ' or data.get('protocol')!=1 or data.get('instance')!=state['instance'] or data.get('version')!=VERSION):raise ValueError('wrong desktop instance')
    if operation=='shutdown' and data.get('stopping') is not True:raise ValueError('unconfirmed stop')
    return data

class DesktopHandshakeError(StartupFailure):
    def __init__(self,message=''):super().__init__('listener_unverified')

def close_authenticated(server,thread):
    # Stop only the server object created in this process, never by port or PID.
    try:
        if thread.is_alive():server.shutdown()
        thread.join(timeout=10)
    finally:server.server_close()
    if thread.is_alive():raise RuntimeError('local listener did not stop cleanly')

def launch_authenticated(db,port,model):
    control=DesktopControl(secrets.token_hex(16),secrets.token_urlsafe(32))
    server=create_server(db,port=port,model=model,control=control)
    state={'instance':control.instance,'token':control.token,'port':server.server_address[1],'version':VERSION}
    thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.1},daemon=False)
    try:thread.start()
    except BaseException:server.server_close();raise
    try:
        # The bound listener must actually return this candidate's identity twice before ready is exposed.
        # The control client disables proxies and redirects. Retry short startup transients only.
        consecutive=0
        for _ in range(6):
            if not thread.is_alive():break
            try:
                info=control_request(state,'ping',timeout=.5)
                if info.get('model') is not (model is not None):raise ValueError('wrong model state')
                consecutive+=1
                if consecutive==2:return server,thread,state
            except (OSError,ValueError,KeyError,TypeError,AttributeError):consecutive=0
            time.sleep(.06)
        raise DesktopHandshakeError('local listener identity could not be verified; no ready state published')
    except BaseException:
        close_authenticated(server,thread);raise

def probe(directory):
    state=read_state(directory)
    if state is None:return None
    try:info=control_request(state,'ping')
    except (OSError,ValueError,KeyError,TypeError,AttributeError):return None
    return {'running':True,'url':f'http://127.0.0.1:{state["port"]}','version':info['version'],'model':info['model']}

def status(directory):
    p=probe(directory)
    if p:return p
    try:
        with FileLease(directory/'instance.lock'):return {'running':False,'state':'stopped'}
    except LeaseBusy:return {'running':False,'state':'starting_or_unverified'}

def notify(message,*,silent=False,error=False):
    # pythonw.exe has no console; a native dialogue is only shown for a relevant result/error.
    if sys.stdout is not None:
        try:print(message,flush=True)
        except UnicodeEncodeError:
            encoding=getattr(sys.stdout,'encoding',None) or 'ascii'
            print(message.encode(encoding,'backslashreplace').decode(encoding),flush=True)
    elif os.name=='nt' and not silent:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,message,'SkillsPulse NZ',0x10 if error else 0x40)

def open_browser(url,silent,wait=False):
    if silent:return
    def go():
        try:
            if webbrowser.open(url,new=1):return
        except Exception:pass
        notify('SkillsPulse 已启动。请在浏览器打开 / Open: '+url)
    if wait:go()
    else:threading.Thread(target=go,daemon=True).start()

def start(directory,db,port=8765,no_browser=False,ai=False,runtime=None,weights=None):
    log_event(directory,'start_requested',preferred_port=port,model=ai)
    require_assets(ROOT/'static',MAIN_ASSETS)
    lock=FileLease(directory/'instance.lock')
    try:lock.acquire()
    except LeaseBusy:
        # A simultaneous launch can happen before the first process writes its address.
        for _ in range(30):
            data=probe(directory)
            if data:
                if ai and not data['model']:notify('SkillsPulse 已在基础模式运行。使用 Stop 后再启动 AI。 / Stop the existing rules-only instance before starting AI.',silent=no_browser)
                log_event(directory,'existing_instance_reused',model=data['model']);open_browser(data['url'],no_browser,wait=True);return 0
            time.sleep(.3)
        raise StartupFailure('instance_busy')
    try:
        p=directory/'state.json'
        if p.exists():p.unlink() # stale path only after winning the exclusive instance lease
        if not Path(db).is_file():raise StartupFailure('data_missing')
        try:result=audit(db)
        except (sqlite3.Error,OSError,ValueError,TypeError) as error:raise StartupFailure('data_invalid') from error
        if not result['ok'] or not all(result[k]>0 for k in ('active_releases','series','observations')):raise StartupFailure('data_invalid')
        with ExitStack() as stack:
            model=None
            if ai:
                try:
                    if runtime is None or weights is None:raise ValueError('model files not selected')
                    model=stack.enter_context(model_session(runtime,weights))
                except (OSError,ValueError,RuntimeError) as e:
                    log_event(directory,'model_fallback',**error_fields(e));notify('本地 AI 未就绪，已回退到可用的统计分析模式。 / Local AI unavailable; continuing in rules-only mode. See LOCAL-AI.md.',silent=no_browser)
            try:server,serving,state=launch_authenticated(db,port,model)
            except (OSError,DesktopHandshakeError) as e:
                if not port or isinstance(e,OSError) and not port_retryable(e,port):
                    if isinstance(e,DesktopHandshakeError):raise
                    raise StartupFailure('listener_unavailable') from e
                # A failed candidate is already closed. A new loopback socket gets a fresh instance and secret.
                log_event(directory,'port_fallback',preferred_port=port,**error_fields(e))
                try:server,serving,state=launch_authenticated(db,0,model)
                except DesktopHandshakeError:raise
                except OSError as secondary:raise StartupFailure('listener_unavailable') from secondary
            try:
                actual_port=state['port']
                try:write_state(directory,state)
                except OSError as error:raise StartupFailure('state_unavailable') from error
                log_event(directory,'ready',actual_port=actual_port,model=model is not None)
                url=f'http://127.0.0.1:{actual_port}';notify('SkillsPulse NZ: '+url,silent=True);open_browser(url,no_browser)
                try:serving.join()
                except KeyboardInterrupt:pass
            finally:
                close_authenticated(server,serving)
                if p.exists():p.unlink()
        return 0
    finally:lock.release();log_event(directory,'instance_lease_released')

def stop(directory):
    log_event(directory,'stop_requested');s=read_state(directory)
    if s is None or probe(directory) is None:
        if status(directory).get('state')=='stopped':return {'stopped':True,'already_stopped':True}
        raise StartupFailure('stop_unverified')
    control_request(s,'shutdown')
    for _ in range(100):
        if status(directory).get('state')=='stopped':log_event(directory,'stop_confirmed');return {'stopped':True,'already_stopped':False}
        time.sleep(.3)
    return {'stopped':False,'stopping':True}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['start','stop','status']);p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--port',type=int,default=8765);p.add_argument('--no-browser',action='store_true');p.add_argument('--ai',action='store_true');p.add_argument('--runtime',type=Path);p.add_argument('--weights',type=Path);args=p.parse_args(argv)
    if not 0<=args.port<=65535:p.error('invalid port')
    directory=None
    try:
        try:directory=instance_dir(ROOT,args.db)
        except (OSError,ValueError,RuntimeError) as error:raise StartupFailure('state_unavailable') from error
        if args.action=='start':return start(directory,args.db,args.port,args.no_browser,args.ai,args.runtime,args.weights)
        result=stop(directory) if args.action=='stop' else status(directory)
        if sys.stdout is not None:notify(json.dumps(result,ensure_ascii=False),silent=args.no_browser)
        elif args.action=='stop':notify('SkillsPulse 已安全停止。 / SkillsPulse stopped.' if result.get('stopped') else '正在停止，请稍后查询状态。 / Stop requested; check status shortly.',silent=args.no_browser)
        else:notify(('SkillsPulse 正在运行 / Running: '+result['url']) if result.get('running') else 'SkillsPulse 未运行或仍在启动。 / Not running or starting.',silent=args.no_browser)
        return 0 if args.action=='status' or result.get('stopped') else 1
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as e:
        code=e.code if isinstance(e,StartupFailure) else 'state_unavailable' if isinstance(e,PermissionError) else 'data_invalid' if isinstance(e,sqlite3.Error) else 'operation_failed'
        if directory is not None:log_event(directory,'operation_failed',failure_code=code,**error_fields(e.__cause__ if isinstance(e,StartupFailure) and e.__cause__ else e))
        notify('SkillsPulse NZ ['+code+'] '+MESSAGES[code],silent=args.no_browser,error=True);return 1
if __name__=='__main__':raise SystemExit(main())
