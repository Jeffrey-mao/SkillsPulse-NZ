"""Prepare and activate a reviewed snapshot, never auto-import unreviewed releases."""
from __future__ import annotations
import argparse,datetime,json,os,shutil,sqlite3
from pathlib import Path
from .import_data import ROOT,parse_stats,parse_mbie_snapshot,parse_figure,FIGURE_TABLES,fetch_pinned,STATS_URL,STATS_HASH
from .lms import LMS_URL,LMS_HASH,LMS_FILENAME,parse_lms
from .db import import_release,connect
from .quality import audit

# Official release calendars checked 2027-01-01. These are reminders, not evidence of publication.
NEXT_RELEASES=[
 {'dataset':'mbie-report-snapshot','planned':'2027-01-29','period':'2026-Q4','source':'https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online/release-calendar'},
 {'dataset':'stats-lms','planned':'2027-02-03','period':'2026-Q4','source':'https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/'},
 {'dataset':'stats-bed','planned':'2027-03-11','period':'2026-Q4','source':'https://www.stats.govt.nz/information-releases/business-employment-data-september-2026-quarter/'}]

def schedule(today=None):
    now=today or datetime.date.today()
    return [item|{'status':'check_publisher' if now>=datetime.date.fromisoformat(item['planned']) else 'scheduled_not_published'} for item in NEXT_RELEASES]

def reviewed_parsers(raw):
    raw=Path(raw)
    return [(parse_stats,(raw/'business-employment-data-september-2026-quarter.zip',)),(parse_lms,(raw/LMS_FILENAME,)),(parse_mbie_snapshot,(raw/'mbie-sep-2026-report-extract.csv',))]+[(parse_figure,(raw/f'figure-{k}.csv',k)) for k in FIGURE_TABLES]

def reconcile_release(db,meta,specs,observations):
    rid=meta['dataset']+'-'+meta['sha256'][:20]
    with connect(db,read_only=True) as con:
        actual=con.execute('SELECT * FROM releases WHERE id=?',(rid,)).fetchone()
        if not actual or any(actual[k]!=meta[k] for k in ('dataset','title','published','source_url','download_url','sha256','filename','bytes','licence_url','attribution','notes')):raise ValueError('source metadata mismatch '+rid)
        av={r['id']:(r['label'],r['grp'],r['unit'],r['adjustment'],json.loads(r['dimensions']),r['metric'],r['caveat']) for r in con.execute('SELECT * FROM series WHERE release_id=?',(rid,))}
        ev={s.id:(s.label,s.group,s.unit,s.adjustment,s.dimensions,s.metric,s.caveat) for s in specs}
        ao={(r['series_id'],r['period']):(r['value'],r['status'],r['raw']) for r in con.execute('SELECT * FROM observations WHERE release_id=?',(rid,))}
        eo={(o.series_id,o.period):(o.value,o.status,o.raw) for o in observations}
        if av!=ev or ao!=eo:raise ValueError('published source reconciliation failed '+rid)
    return {'release_id':rid,'series':len(specs),'observations':len(observations)}

def deep_reconcile(db,raw):
    return [reconcile_release(db,*fn(*args)) for fn,args in reviewed_parsers(raw)]

def stage(db,candidate,raw,download=False):
    db,candidate,raw=Path(db).resolve(),Path(candidate).resolve(),Path(raw).resolve()
    if db==candidate or candidate.exists():raise ValueError('choose a fresh, separate candidate path')
    if not candidate.parent.is_dir():raise ValueError('candidate directory must exist')
    stats=raw/'business-employment-data-september-2026-quarter.zip';lms=raw/LMS_FILENAME
    if download:fetch_pinned(STATS_URL,stats,STATS_HASH);fetch_pinned(LMS_URL,lms,LMS_HASH)
    # Stage from SQLite online backup so every existing release is retained, even if inactive.
    created=False
    try:
        candidate.touch(exist_ok=False);created=True
        if db.exists():
            with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(candidate) as dst:src.backup(dst)
        imported=[];reconciled=[]
        for fn,args in reviewed_parsers(raw):
            m,s,o=fn(*args);imported.append(import_release(candidate,m,s,o));reconciled.append(reconcile_release(candidate,m,s,o))
        result=audit(candidate,raw)
        if not result['ok']:raise ValueError('candidate integrity/provenance failed: '+str(result['failures']))
        return {'candidate':str(candidate),'imported':imported,'audit':result,'reconciled':reconciled,'activated':False}
    except Exception:
        if created and candidate.exists():candidate.unlink()
        raise

def activate(db,candidate,raw,backup):
    db,candidate,raw,backup=map(lambda x:Path(x).resolve(),(db,candidate,raw,backup))
    if len({db,candidate,backup})!=3 or backup.exists() or not db.is_file() or not candidate.is_file():raise ValueError('existing current + candidate and new backup must be distinct')
    if candidate.parent!=db.parent:raise ValueError('candidate must be in the DB directory for an atomic replace')
    result=audit(candidate,raw)
    if not result['ok']:raise ValueError('candidate integrity/provenance failed')
    current=audit(db)
    before={x['release_id'] for x in current['releases']};after={x['release_id'] for x in result['releases']}
    if not before<=after or result['observations']<current['observations']:raise ValueError('candidate would discard published history')
    deep_reconcile(candidate,raw)
    # Operator must stop all writers; application is read-only. Refuse active journal sidecars.
    if any(Path(str(p)+suffix).exists() for p in (db,candidate) for suffix in ('-wal','-shm','-journal')):raise ValueError('close all database writers before activation')
    with backup.open('xb') as b,db.open('rb') as f:shutil.copyfileobj(f,b);b.flush();os.fsync(b.fileno())
    with candidate.open('rb') as f:os.fsync(f.fileno())
    os.replace(candidate,db)
    return {'activated':True,'backup':str(backup),'audit':result}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['check','stage','activate']);p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--raw',type=Path,default=ROOT/'data/raw');p.add_argument('--candidate',type=Path);p.add_argument('--backup',type=Path);p.add_argument('--download-reviewed',action='store_true');p.add_argument('--deep',action='store_true',help='fully reconcile every reviewed source observation in check mode');a=p.parse_args()
    if a.action=='check':
        result={'audit':audit(a.db,a.raw),'release_calendar':schedule()};ok=result['audit']['ok']
        if ok and a.deep:result['reconciled']=deep_reconcile(a.db,a.raw)
    elif a.action=='stage' and a.candidate:result=stage(a.db,a.candidate,a.raw,a.download_reviewed);ok=True
    elif a.action=='activate' and a.candidate and a.backup:result=activate(a.db,a.candidate,a.raw,a.backup);ok=True
    else:p.error('stage needs --candidate; activate needs --candidate and --backup')
    print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(0 if ok else 1)
if __name__=='__main__':main()
