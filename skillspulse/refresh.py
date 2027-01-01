"""Prepare and activate a reviewed snapshot, never auto-import unreviewed releases."""
from __future__ import annotations
import argparse,datetime,json,sqlite3,secrets
from pathlib import Path
from .import_data import ROOT,parse_stats,parse_mbie_snapshot,parse_figure,FIGURE_TABLES,fetch_pinned,STATS_URL,STATS_HASH,install_reviewed_small_sources
from .lms import LMS_URL,LMS_HASH,LMS_FILENAME,parse_lms
from .db import import_release,connect,list_releases
from .quality import audit
from .leases import FileLease,db_lease_path
from .discovery import probe_due
from contextlib import closing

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
    result=[reconcile_release(db,*fn(*args)) for fn,args in reviewed_parsers(raw)]
    if {r['id'] for r in list_releases(db)}!={r['release_id'] for r in result}:raise ValueError('unreviewed release exists in database; add a pinned parser before activation')
    return result

def stage(db,candidate,raw,download=False):
    db,candidate,raw=Path(db).resolve(),Path(candidate).resolve(),Path(raw).resolve()
    if db==candidate or candidate.exists():raise ValueError('choose a fresh, separate candidate path')
    if not candidate.parent.is_dir():raise ValueError('candidate directory must exist')
    stats=raw/'business-employment-data-september-2026-quarter.zip';lms=raw/LMS_FILENAME
    if download:install_reviewed_small_sources(raw);fetch_pinned(STATS_URL,stats,STATS_HASH);fetch_pinned(LMS_URL,lms,LMS_HASH)
    # Stage from SQLite online backup so every existing release is retained, even if inactive.
    created=False
    try:
        candidate.touch(exist_ok=False);created=True
        if db.exists():
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as src,closing(sqlite3.connect(candidate)) as dst:src.backup(dst)
        imported=[];reconciled=[]
        for fn,args in reviewed_parsers(raw):
            m,s,o=fn(*args);imported.append(import_release(candidate,m,s,o));reconciled.append(reconcile_release(candidate,m,s,o))
        result=audit(candidate,raw)
        if not result['ok']:raise ValueError('candidate integrity/provenance failed: '+str(result['failures']))
        if {r['release_id'] for r in result['releases']}!={r['release_id'] for r in reconciled}:raise ValueError('unreviewed release exists in candidate')
        return {'candidate':str(candidate),'imported':imported,'audit':result,'reconciled':reconciled,'activated':False}
    except Exception:
        if created and candidate.exists():candidate.unlink()
        raise

def activate(db,candidate,raw,backup,receipt=None):
    """Explicit reviewed activation. The old no-receipt entry is no longer allowed."""
    if receipt is None:raise ValueError('unchanged explicit review receipt required')
    from .review import activate_reviewed
    return activate_reviewed(db,candidate,raw,backup,receipt)

def rebuild(db,raw,backup,download=False):
    db,raw,backup=map(lambda x:Path(x).resolve(),(db,raw,backup))
    if not db.is_file() or backup.exists() or backup==db:raise ValueError('current DB and unused backup path required')
    with FileLease(db_lease_path(db)):pass # Refuse an already open app before an expensive rebuild.
    candidate=db.with_name(db.stem+'.candidate-'+secrets.token_hex(8)+'.sqlite3')
    staged=stage(db,candidate,raw,download)
    # On activation failure retain candidate and existing DB for safe diagnosis.
    from .review import prepare_review,activate_reviewed
    receipt=prepare_review(db,candidate,raw,'activate')
    if not receipt['review']['allowed'] or receipt['review']['diff']['logical_change']:raise ValueError('rebuild would change reviewed source state; candidate retained for explicit review/activation')
    result=activate_reviewed(db,candidate,raw,backup,receipt);return result|{'reconciled':staged['reconciled']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['check','discover','stage','review','activate','rollback','rebuild']);p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--raw',type=Path,default=ROOT/'data/raw');p.add_argument('--candidate',type=Path);p.add_argument('--backup',type=Path);p.add_argument('--review',type=Path,help='new review output or existing unchanged approval receipt');p.add_argument('--purpose',choices=['activate','rollback'],default='activate',help='review purpose only');p.add_argument('--download-reviewed',action='store_true');p.add_argument('--as-of',type=datetime.date.fromisoformat,help='explicit calendar date, not evidence of publication');p.add_argument('--deep',action='store_true',help='fully reconcile every reviewed source observation in check mode');p.add_argument('--reviewed-subset',action='store_true',help='explicitly check a restored older reviewed subset, never a new release');a=p.parse_args()
    if a.reviewed_subset and not (a.action=='check' and a.deep):p.error('--reviewed-subset requires check --deep')
    if a.action=='check':
        result={'audit':audit(a.db,a.raw),'release_calendar':schedule(a.as_of)};ok=result['audit']['ok']
        if ok and a.deep:
            if a.reviewed_subset:
                from .review import reconcile_known_subset
                result['reconciled']=reconcile_known_subset(a.db,a.raw);result['scope']='explicit reviewed subset only; not full current source catalog'
            else:result['reconciled']=deep_reconcile(a.db,a.raw);result['scope']='full current pinned source catalog'
    elif a.action=='discover':result={'as_of':str(a.as_of or datetime.date.today()),'checked':probe_due(schedule(a.as_of)),'note':'Read-only metadata candidates only; no new bytes imported or activated.'};ok=True
    elif a.action=='rebuild' and a.backup:result=rebuild(a.db,a.raw,a.backup,a.download_reviewed);ok=True
    elif a.action=='stage' and a.candidate:result=stage(a.db,a.candidate,a.raw,a.download_reviewed);ok=True
    elif a.action=='review' and a.candidate:
        from .review import prepare_review,write_review
        result=prepare_review(a.db,a.candidate,a.raw,a.purpose);ok=result['review']['allowed']
        if a.review:write_review(a.review,result)
    elif a.action in {'activate','rollback'} and a.candidate and a.backup and a.review:
        from .review import activate_reviewed,rollback_reviewed,read_review
        operation=activate_reviewed if a.action=='activate' else rollback_reviewed;result=operation(a.db,a.candidate,a.raw,a.backup,read_review(a.review));ok=True
    else:p.error('stage needs --candidate; review needs --candidate (optional --review output); activate/rollback require --candidate, --backup, and unchanged --review; rebuild needs --backup')
    print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit(0 if ok else 1)
if __name__=='__main__':main()
