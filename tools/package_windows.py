"""Create an auditable offline Windows x64 portable staging folder, without compiling on Linux."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,stat,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RUNTIME_URL='https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip'
RUNTIME_SHA='52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
RUNTIME_BYTES=12663205

def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

def copy_reviewed_data(source,dest):
 # A release is never a directory copy of working data: exclude every operator backup,
 # review receipt, unreviewed file, diagnostic and local workspace by positive allowlist.
 if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
 from skillspulse.quality import audit
 from skillspulse.refresh import reviewed_parsers,deep_reconcile
 from skillspulse.leases import FileLease,db_lease_path
 source,dest=Path(source),Path(dest);db=source/'skillspulse.sqlite3';raw=source/'raw'
 if dest.exists() or db.is_symlink() or raw.is_symlink() or not db.is_file() or not raw.is_dir():raise ValueError('reviewed source data/destination invalid')
 with FileLease(db_lease_path(db)):
  if any(Path(str(db)+suffix).exists() for suffix in ('-wal','-shm','-journal')):raise ValueError('close data writers before packaging')
  result=audit(db,raw)
  if not result['ok']:raise ValueError('supply only the reviewed statistics snapshot')
  deep_reconcile(db,raw);before=sha(db);dest.mkdir();(dest/'raw').mkdir()
  try:
   shutil.copy2(db,dest/db.name)
   for _,args in reviewed_parsers(raw):
    f=Path(args[0])
    if f.is_symlink() or not f.is_file():raise ValueError('invalid reviewed raw file')
    shutil.copy2(f,dest/'raw'/f.name)
   if sha(db)!=before or sha(dest/db.name)!=before:raise ValueError('database changed during packaging')
   copied=audit(dest/db.name,dest/'raw')
   if not copied['ok']:raise ValueError('copied snapshot raw verification failed')
   deep_reconcile(dest/db.name,dest/'raw');return copied
  except BaseException:
   shutil.rmtree(dest);raise

def copy_census_reference(source,dest):
 # The 7 quarterly source files and maintenance allowlist remain untouched.
 # A separate immutable source is deliberately packaged only after deep reconciliation.
 if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
 from skillspulse.census_occupation import reconcile
 from skillspulse.occupation_service import NAME,RAW_NAME
 source,dest=Path(source),Path(dest);db=source/NAME;raw_dir=source/'reference';raw=raw_dir/RAW_NAME
 target_db=dest/NAME;target_raw_dir=dest/'reference';target_raw=target_raw_dir/RAW_NAME
 if source.is_symlink() or dest.is_symlink() or raw_dir.is_symlink() or db.is_symlink() or raw.is_symlink() or not db.is_file() or not raw.is_file() or target_db.exists() or target_db.is_symlink() or target_raw_dir.exists() or target_raw_dir.is_symlink():raise ValueError('approved occupation reference missing or destination exists')
 if any(Path(str(db)+suffix).exists() for suffix in ('-wal','-shm','-journal')):raise ValueError('occupation reference sidecar present')
 before=(sha(db),sha(raw));receipt=reconcile(db,raw)
 try:
  target_raw_dir.mkdir();shutil.copy2(db,target_db);shutil.copy2(raw,target_raw)
  if (sha(db),sha(raw))!=before or (sha(target_db),sha(target_raw))!=before:raise ValueError('occupation reference changed during packaging')
  reconcile(target_db,target_raw)
  return receipt
 except BaseException:
  if target_db.exists():target_db.unlink()
  if target_raw_dir.exists():shutil.rmtree(target_raw_dir)
  raise

def package(runtime,output):
 runtime=Path(runtime).resolve();output=Path(output).resolve()
 if runtime.stat().st_size!=RUNTIME_BYTES or sha(runtime)!=RUNTIME_SHA:raise ValueError('official embedded Python SHA-256/size mismatch')
 if output.exists():raise ValueError('output must be a new directory')
 output.mkdir(parents=True)
 try:
  runtime_dir=output/'runtime';runtime_dir.mkdir()
  with zipfile.ZipFile(runtime) as z:
   infos=z.infolist()
   if len(infos)!=37 or sum(x.file_size for x in infos)>30_000_000 or any(Path(x.filename).name!=x.filename or x.is_dir() or stat.S_ISLNK(x.external_attr>>16) for x in infos):raise ValueError('unexpected runtime zip entries')
   if z.testzip() is not None:raise ValueError('corrupt runtime archive')
   required={'python.exe','pythonw.exe','python314._pth','python314.zip','_sqlite3.pyd','sqlite3.dll','LICENSE.txt'}
   if not required<=set(z.namelist()):raise ValueError('required embedded runtime members missing')
   for e in infos:(runtime_dir/e.filename).write_bytes(z.read(e))
  # Isolated Python embedded paths; explicitly include only packaged app and no user site/pip.
  (runtime_dir/'python314._pth').write_bytes(b'python314.zip\r\n.\r\n..\\app\r\n# import site deliberately disabled\r\n')
  # Keep native runtime preflight exactly aligned with the actual verified embedded ZIP and customized path file.
  launcher_source=(ROOT/'tools/windows/Launcher.cs').read_text(encoding='utf-8')
  pairs=re.findall(r'\{"([^"]+)","([a-f0-9]{64})"\}',launcher_source)
  runtime_expected={p.name:sha(p) for p in runtime_dir.iterdir() if p.is_file()}
  if len(pairs)!=len(runtime_expected) or dict(pairs)!=runtime_expected:raise ValueError('native runtime preflight does not match packaged verified files')
  code_section=launcher_source.split('string[] AppChecks = new string[] {',1)[1].split('};',1)[0]
  code_files=re.findall(r'"([^"]+\.py)"',code_section)
  if sorted(code_files)!=sorted(p.name for p in (ROOT/'skillspulse').glob('*.py')):raise ValueError('native app preflight does not match actual application modules')
  app=output/'app';app.mkdir()
  for directory in ('skillspulse','static','docs'):
   shutil.copytree(ROOT/directory,app/directory,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.sqlite3-*','*.partial','*.lock','*.candidate-*','*.backup*','workspace-v1.json','workspaces-v2.json','workspace-v1.lock','workspaces-v2.lock','.skillspulse-workspace*.tmp','preferences-v1.json','preferences-v1.lock','.skillspulse-preferences-*.tmp','.skillspulse-recovery-*','watch-v1.json','.skillspulse-watch-*.tmp','watch-v1.lock','source-check-v1.json','.skillspulse-source-check-*.tmp'))
  copy_reviewed_data(ROOT/'data',app/'data')
  copy_census_reference(ROOT/'data',app/'data')
  for file in ('README.md','GLOSSARY.md'):shutil.copy2(ROOT/file,app/file)
  shutil.copytree(ROOT/'tools/windows',output/'launcher')
  (output/'models'/'llama').mkdir(parents=True)
  (output/'README-FIRST.txt').write_text('SkillsPulse NZ | Windows x64 portable\n\n1. Extract the entire folder into a new local directory. Keep your previous version and personal state.\n2. If SkillsPulse.exe is present, double-click it. The verified bundled Python runtime starts a localhost-only service and opens your browser. No system Python, Node.js or paid API needed.\n3. Close the service with Stop SkillsPulse.exe, not just the browser. Optional AI requires separate verified files; the standard app works without them.\n4. If launch fails, preserve your existing files. Check the short repair code or see app/docs/WINDOWS-PORTABLE.md. Never share state.json or tokens.\n5. If the folder is uncompiled staging, use launcher/Build-Launchers.ps1 following the Windows developer build guide; do not distribute a single EXE.\n\n请完整解压到新目录，保留旧版及个人数据。如已有 SkillsPulse.exe，双击即可；关闭服务请使用 Stop SkillsPulse.exe。AI 可选且不自动下载。不需要系统 Python、Node.js 或付费接口。启动失败时查看错误码和安装指南，不要删除原数据。若是未编译候选包，请先按开发者指南编译。\n',encoding='utf-8-sig')
  manifest={p.relative_to(output).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(output.rglob('*')) if p.is_file()}
  (output/'PACKAGE-MANIFEST.json').write_text(json.dumps({'version':'phase23','runtime_source':RUNTIME_URL,'runtime_original_sha256':RUNTIME_SHA,'runtime_original_bytes':RUNTIME_BYTES,'launcher_compiled':False,'note':'Only python314._pth customized for packaged app; original LICENSE included. Native launchers must be built and tested on Windows.','files':manifest},indent=2)+'\n')
  return {'files':len(manifest),'bytes':sum(v['bytes'] for v in manifest.values()),'output':str(output)}
 except Exception:
  # Output was newly created for this operation; no pre-existing user directory is deleted.
  shutil.rmtree(output);raise

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime-zip',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();print(json.dumps(package(a.runtime_zip,a.output),indent=2))
