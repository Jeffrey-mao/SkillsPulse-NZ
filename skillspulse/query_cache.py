"""Bounded, single-flight cache of public source metadata and observations, never user questions."""
from __future__ import annotations
import functools,json,threading
from pathlib import Path
from . import db

class SnapshotChanged(RuntimeError):pass

def snapshot_signature(path):
    path=Path(path).resolve()
    def sig(p):
        st=p.stat();return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    main=sig(path);wal=Path(str(path)+'-wal')
    try:sidecar=sig(wal)
    except FileNotFoundError:sidecar=None
    return main,sidecar

_LOCK=threading.RLock()
def public_reader(fn,size):
    @functools.lru_cache(maxsize=size)
    def cached(path,epoch,args):
        result=fn(path,*args)
        if snapshot_signature(path)!=epoch:raise SnapshotChanged('source changed during read')
        return json.dumps(result,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    def wrapped(path,*args):
        path=str(Path(path).resolve());epoch=snapshot_signature(path)
        with _LOCK:payload=cached(path,epoch,args)
        # Callers get independent JSON values, so modifying a result cannot poison the cache.
        return json.loads(payload)
    return wrapped

list_releases=public_reader(db.list_releases,24)
catalog=public_reader(db.catalog,48)
trend=public_reader(db.trend,128)
