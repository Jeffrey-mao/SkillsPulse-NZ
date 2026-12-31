from __future__ import annotations
import argparse,csv,io,json,os,re,sqlite3,urllib.parse
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .db import list_releases,catalog,trend
from .questions import answer,make_report
ROOT=Path(__file__).resolve().parents[1]; STATIC=ROOT/'static'

def create_server(db_path,host='127.0.0.1',port=8765):
    db_path=Path(db_path).resolve()
    if not db_path.is_file():raise FileNotFoundError('Database missing; run python -m skillspulse.import_data')
    if host not in {'127.0.0.1','localhost','::1'}:raise ValueError('Phase 2 server is loopback only')
    class Handler(BaseHTTPRequestHandler):
        server_version='SkillsPulse/0.2'
        def log_message(self,fmt,*args): pass
        def send_content(self,code,body,mime,headers=None):
            self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; object-src 'none'")
            for k,v in (headers or {}).items():self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def data(self,body,code=200): self.send_content(code,json.dumps(body,ensure_ascii=False,allow_nan=False).encode(),'application/json; charset=utf-8')
        def do_GET(self):
            # Only local Host; no cross-origin access/SSRF or path traversal. Host without port allowed.
            host=self.headers.get('Host','').lower()
            if not re.fullmatch(r'(?:localhost|127\.0\.0\.1|\[::1\])(?::\d{1,5})?',host):return self.data({'error':'invalid host'},400)
            if len(self.path)>8192:return self.data({'error':'request too long'},414)
            url=urllib.parse.urlsplit(self.path);path=url.path
            try:
                params=urllib.parse.parse_qs(url.query,strict_parsing=True,keep_blank_values=True,max_num_fields=4)
                if any(len(v)!=1 for v in params.values()):raise ValueError('duplicate parameter')
                if path in {'/api/question','/api/report'}:
                    if set(params)!={'q'} or not params['q'][0] or len(params['q'][0])>400:raise ValueError('one bounded question required')
                    result=answer(db_path,params['q'][0])
                    if path=='/api/question':return self.data(result)
                    if not result.get('source'):return self.data({'error':'no source evidence for a report'},400)
                    return self.send_content(200,make_report(result).encode('utf-8'),'text/markdown; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-statistical-report.md"'})
                if path=='/api/releases':
                    if params:raise ValueError('unexpected parameter')
                    return self.data(list_releases(db_path))
                if path=='/api/catalog':
                    if set(params)!={'release'} or not params['release'][0]:raise ValueError('release required')
                    return self.data(catalog(db_path,params['release'][0]))
                if path in {'/api/trend','/api/download'}:
                    if set(params)!={'release','series'} or not all(v[0] for v in params.values()):raise ValueError('release and series required')
                    result=trend(db_path,params['release'][0],params['series'][0])
                    if path=='/api/trend':return self.data(result)
                    release=next(x for x in list_releases(db_path) if x['id']==params['release'][0]); s=result['series']; buf=io.StringIO(newline=''); writer=csv.writer(buf)
                    writer.writerow(['release','series','label','period','value','unit','adjustment','status','raw_value','source_url','download_url','source_sha256','licence','attribution'])
                    for o in result['observations']:
                        writer.writerow([release['title'],s['id'],s['label'],o['period'],o['value'] if o['value'] is not None else '',s['unit'],s['adjustment'],o['status'],o['raw'],release['source_url'],release['download_url'],release['sha256'],release['licence_url'],release['attribution']])
                    return self.send_content(200,buf.getvalue().encode('utf-8-sig'),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="skillspulse-series.csv"'})
                if path in {'/','/index.html','/app.js','/style.css'} and not params:
                    name={'/':'index.html'}.get(path,path[1:]); mime={'index.html':'text/html; charset=utf-8','app.js':'application/javascript; charset=utf-8','style.css':'text/css; charset=utf-8'}[name];return self.send_content(200,(STATIC/name).read_bytes(),mime)
                return self.data({'error':'not found'},404)
            except ValueError:return self.data({'error':'invalid query'},400)
            except LookupError:return self.data({'error':'series or release not found'},404)
            except sqlite3.Error:return self.data({'error':'data store unavailable'},503)
        def do_POST(self):return self.data({'error':'read only'},405)
    return ThreadingHTTPServer((host,port),Handler)

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--port',type=int,default=8765);a=p.parse_args();server=create_server(a.db,port=a.port)
    print(f'SkillsPulse NZ: http://127.0.0.1:{server.server_address[1]}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
