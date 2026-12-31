from __future__ import annotations
from contextlib import contextmanager
import sqlite3, json, math, re
from dataclasses import dataclass
from pathlib import Path

SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS releases(id TEXT PRIMARY KEY, dataset TEXT NOT NULL, title TEXT NOT NULL, published TEXT NOT NULL, retrieved TEXT NOT NULL, source_url TEXT NOT NULL, download_url TEXT NOT NULL, attribution TEXT NOT NULL, licence_url TEXT NOT NULL, sha256 TEXT NOT NULL, filename TEXT NOT NULL, bytes INTEGER NOT NULL CHECK(bytes>0), notes TEXT NOT NULL, UNIQUE(dataset,sha256));
CREATE TABLE IF NOT EXISTS series(release_id TEXT NOT NULL REFERENCES releases(id), id TEXT NOT NULL, label TEXT NOT NULL, grp TEXT NOT NULL, unit TEXT NOT NULL, adjustment TEXT NOT NULL, dimensions TEXT NOT NULL, metric TEXT NOT NULL, caveat TEXT NOT NULL, PRIMARY KEY(release_id,id));
CREATE TABLE IF NOT EXISTS observations(release_id TEXT NOT NULL, series_id TEXT NOT NULL, period TEXT NOT NULL, value REAL, status TEXT NOT NULL, raw TEXT NOT NULL, PRIMARY KEY(release_id,series_id,period), FOREIGN KEY(release_id,series_id) REFERENCES series(release_id,id));
CREATE TABLE IF NOT EXISTS active(dataset TEXT PRIMARY KEY, release_id TEXT NOT NULL REFERENCES releases(id));
CREATE INDEX IF NOT EXISTS series_group ON series(release_id,grp,label);
'''
@dataclass(frozen=True)
class Series:
    id:str; label:str; group:str; unit:str; adjustment:str; dimensions:dict; metric:str; caveat:str=''
@dataclass(frozen=True)
class Observation:
    series_id:str; period:str; value:float|None; status:str; raw:str

@contextmanager
def connect(path:Path|str, *, read_only=False):
    path=Path(path).resolve()
    con=sqlite3.connect(path.as_uri()+'?mode=ro' if read_only else str(path),uri=read_only,timeout=5)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON'); con.execute('PRAGMA busy_timeout=5000')
    try: yield con
    finally: con.close()

def initialize(path):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    with connect(path) as con: con.executescript(SCHEMA)

def import_release(path, meta, series, observations):
    """Validate first, atomically store an official release and select it as active."""
    if not re.fullmatch(r'[a-f0-9]{64}',meta['sha256']): raise ValueError('invalid artifact hash')
    specs={s.id:s for s in series}
    if not specs or len(specs)!=len(series):raise ValueError('duplicate or absent series')
    seen=set(); counts={k:0 for k in specs}
    for o in observations:
        if o.series_id not in specs or not re.fullmatch(r'\d{4}-Q[1-4]',o.period):raise ValueError('invalid series or quarter')
        key=(o.series_id,o.period)
        if key in seen:raise ValueError(f'duplicate observation {key}')
        seen.add(key); counts[o.series_id]+=1
        if o.value is None and not o.status: raise ValueError('missing value needs source status')
        if o.value is not None and (type(o.value) not in (int,float) or not math.isfinite(o.value) or (o.value<0 and specs[o.series_id].unit!='Percent change (year-on-year)') or (specs[o.series_id].unit=='Percent rate' and o.value>100)):raise ValueError('invalid nonnegative metric')
    if not observations or any(not n for n in counts.values()):raise ValueError('empty series')
    initialize(path)
    release_id=meta['dataset']+'-'+meta['sha256'][:20]
    with connect(path) as con:
        with con:
            old=con.execute('SELECT * FROM releases WHERE dataset=? AND sha256=?',(meta['dataset'],meta['sha256'])).fetchone()
            if old:
                if old['id']!=release_id:raise ValueError('existing artifact ID mismatch')
                con.execute('INSERT INTO active VALUES(?,?) ON CONFLICT(dataset) DO UPDATE SET release_id=excluded.release_id WHERE active.release_id<>excluded.release_id',(meta['dataset'],release_id)); return {'release_id':release_id,'idempotent':True,'series':len(series),'observations':len(observations)}
            keys=('dataset','title','published','retrieved','source_url','download_url','attribution','licence_url','sha256','filename','bytes','notes')
            con.execute('INSERT INTO releases VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(release_id,*[meta[k] for k in keys]))
            con.executemany('INSERT INTO series VALUES(?,?,?,?,?,?,?,?,?)',[(release_id,s.id,s.label,s.group,s.unit,s.adjustment,json.dumps(s.dimensions,ensure_ascii=False,sort_keys=True),s.metric,s.caveat) for s in series])
            con.executemany('INSERT INTO observations VALUES(?,?,?,?,?,?)',[(release_id,o.series_id,o.period,o.value,o.status,o.raw) for o in observations])
            con.execute('INSERT INTO active VALUES(?,?) ON CONFLICT(dataset) DO UPDATE SET release_id=excluded.release_id',(meta['dataset'],release_id))
    return {'release_id':release_id,'idempotent':False,'series':len(series),'observations':len(observations),'missing':sum(o.value is None for o in observations)}

def list_releases(path):
    with connect(path,read_only=True) as con:
        return [dict(x) for x in con.execute('SELECT r.*, r.id IN (SELECT release_id FROM active) AS active, (SELECT count(*) FROM series WHERE release_id=r.id) AS series_count,(SELECT count(*) FROM observations WHERE release_id=r.id) AS observation_count FROM releases r ORDER BY dataset,published DESC,retrieved DESC')]

def catalog(path,release):
    with connect(path,read_only=True) as con:
        if not con.execute('SELECT 1 FROM releases WHERE id=?',(release,)).fetchone():raise LookupError('unknown release')
        return [dict(x)|{'dimensions':json.loads(x['dimensions'])} for x in con.execute('SELECT s.id,s.label,s.grp,s.unit,s.adjustment,s.dimensions,s.metric,s.caveat,count(o.period) AS points,min(o.period) AS first,max(o.period) AS last FROM series s JOIN observations o ON s.release_id=o.release_id AND s.id=o.series_id WHERE s.release_id=? GROUP BY s.id ORDER BY s.grp,s.label,s.id',(release,))]

def trend(path,release,series):
    with connect(path,read_only=True) as con:
        row=con.execute('SELECT * FROM series WHERE release_id=? AND id=?',(release,series)).fetchone()
        if not row:raise LookupError('unknown series')
        obs=[dict(x) for x in con.execute('SELECT period,value,status,raw FROM observations WHERE release_id=? AND series_id=? ORDER BY period',(release,series))]
        return {'series':dict(row)|{'dimensions':json.loads(row['dimensions'])},'observations':obs}
