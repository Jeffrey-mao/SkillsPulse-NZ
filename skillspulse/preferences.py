"""Two explicit, non-sensitive UI preferences in stable local per-user state."""
from __future__ import annotations
import os,secrets,tempfile,threading
from pathlib import Path
from .evidence import canonical
from .insights import strict_json
from .leases import FileLease,LeaseBusy,state_base
from .workspace import WorkspaceConflict,WorkspaceUnavailable,integer
FORMAT='skillspulse-ui-preferences';VERSION=1;MAX_BYTES=2048
def defaults():return {'format':FORMAT,'version':VERSION,'revision':0,'language':'en','guide_hidden':False}
def validate(doc):
 if not isinstance(doc,dict) or set(doc)!={'format','version','revision','language','guide_hidden'} or doc['format']!=FORMAT or type(doc['version']) is not int or doc['version']!=VERSION or not integer(doc['revision']) or not isinstance(doc['language'],str) or doc['language'] not in ('en','zh') or type(doc['guide_hidden']) is not bool:raise ValueError('invalid preference document')
 return doc
class PreferencesStore:
 def __init__(self,path=None):
  self.path=Path(path) if path is not None else state_base()/'preferences-v1.json';self.lock=threading.RLock();self.csrf=secrets.token_urlsafe(32)
 def _load(self):
  try:
   if self.path.is_symlink():raise ValueError('unsafe preference path')
   if not self.path.exists():return defaults(),False
   if not self.path.is_file() or self.path.stat().st_size>MAX_BYTES:raise ValueError('invalid preference file')
   return validate(strict_json(self.path.read_bytes())),True
  except (ValueError,UnicodeError,OSError) as e:raise WorkspaceUnavailable('preferences damaged; preserve original file') from e
 def _save(self,doc):
  body=canonical(validate(doc))
  if len(body)>MAX_BYTES or self.path.is_symlink():raise WorkspaceUnavailable('unsafe preference destination')
  self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700);fd,temp=tempfile.mkstemp(prefix='.skillspulse-preferences-',suffix='.tmp',dir=self.path.parent)
  try:
   with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
   os.replace(temp,self.path)
  finally:
   if os.path.exists(temp):os.unlink(temp)
 def _view(self,d,persisted):return {'revision':d['revision'],'language':d['language'],'guide_hidden':d['guide_hidden'],'persisted':persisted,'csrf':self.csrf}
 def view(self):
  with self.lock:d,persisted=self._load();return self._view(d,persisted)
 def mutate(self,body):
  if not isinstance(body,dict) or set(body)!={'revision','language','guide_hidden'} or not integer(body['revision']) or not isinstance(body['language'],str) or body['language'] not in ('en','zh') or type(body['guide_hidden']) is not bool:raise ValueError('invalid preference operation')
  try:
   with self.lock,FileLease(self.path.with_suffix('.lock')):
    doc,persisted=self._load()
    if doc['revision']!=body['revision']:raise WorkspaceConflict('preferences changed; refresh')
    if persisted and all(doc[k]==body[k] for k in ('language','guide_hidden')):return self._view(doc,True)
    doc.update(language=body['language'],guide_hidden=body['guide_hidden'],revision=doc['revision']+1);self._save(doc)
    return self._view(doc,True)
  except (OSError,LeaseBusy) as e:raise WorkspaceUnavailable('preferences unavailable; keep existing file') from e
