"""Run SkillsPulse with an operator-provided local llama-server and pinned Qwen model."""
from __future__ import annotations
import argparse,os,secrets,socket,subprocess,time,urllib.request,json
from contextlib import contextmanager
from pathlib import Path
from .import_data import ROOT,file_sha
from .insights import LocalModel
from .server import create_server

MODEL_NAME='qwen2.5-0.5b-instruct'
WEIGHTS_SHA='74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db'
WEIGHTS_SIZE=491400032

def check_weights(path):
    path=Path(path).resolve()
    if not path.is_file() or path.stat().st_size!=WEIGHTS_SIZE or file_sha(path)!=WEIGHTS_SHA:raise ValueError('Wrong model file; use the exact verified Qwen2.5 0.5B Q4_K_M from docs/LOCAL-AI.md')
    return path

@contextmanager
def model_session(runtime,weights,threads=2):
    """Launch only the operator-selected runtime with the publisher-pinned local model."""
    runtime=Path(runtime).resolve();model_path=check_weights(weights)
    if not runtime.is_file():raise ValueError('llama-server runtime missing (see docs/LOCAL-AI.md)')
    if not 1<=threads<=8:raise ValueError('invalid thread count')
    with socket.socket() as s:s.bind(('127.0.0.1',0));model_port=s.getsockname()[1]
    key=secrets.token_urlsafe(32);model=LocalModel(model_port,MODEL_NAME,key);env=os.environ|{'LLAMA_API_KEY':key}
    proc=subprocess.Popen([str(runtime),'--host','127.0.0.1','--port',str(model_port),'--alias',MODEL_NAME,'--model',str(model_path),'-t',str(threads),'-c','2048','-ngl','0','-np','1','--no-ui','--no-slots'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
    try:
        for _ in range(120):
            if proc.poll() is not None:raise RuntimeError('Local model did not start; verify runtime, permissions and available memory')
            try:
                from .insights import NoRedirect
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect());req=urllib.request.Request(f'http://127.0.0.1:{model_port}/v1/models',headers={'Authorization':'Bearer '+key})
                with opener.open(req,timeout=1) as r:
                    if any(x['id']==MODEL_NAME for x in json.loads(r.read(65536))['data']):break
            except (OSError,KeyError,ValueError):pass
            time.sleep(.5)
        else:raise RuntimeError('Local model startup timed out; standard rules-only app is still available')
        yield model
    finally:
        if proc.poll() is None:proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',type=Path,required=True);p.add_argument('--weights',type=Path,required=True);p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--port',type=int,default=8765);p.add_argument('--threads',type=int,choices=range(1,9),default=2);args=p.parse_args()
    try:
        with model_session(args.runtime,args.weights,args.threads) as model:
            app=create_server(args.db,port=args.port,model=model)
            print(f'SkillsPulse NZ with optional local model: http://127.0.0.1:{app.server_address[1]}',flush=True)
            try:app.serve_forever()
            finally:app.server_close()
    except KeyboardInterrupt:pass
if __name__=='__main__':main()
