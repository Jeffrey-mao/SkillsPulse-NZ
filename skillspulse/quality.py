"""Read-only data integrity and raw provenance checks; no downloads or mutation."""
from __future__ import annotations
import argparse,json,re,math
from pathlib import Path
from .db import connect,list_releases
from .import_data import file_sha,ROOT

def audit(db,raw=None):
    failures=[];details=[]
    with connect(db,read_only=True) as con:
        integrity=con.execute('PRAGMA quick_check').fetchone()[0]
        fk=len(con.execute('PRAGMA foreign_key_check').fetchall())
        if integrity!='ok':failures.append('database integrity failed')
        if fk:failures.append('foreign keys failed')
        bad_period=bad_number=bad_null=0
        for o in con.execute('SELECT o.period,o.value,o.status,s.unit FROM observations o JOIN series s ON o.release_id=s.release_id AND o.series_id=s.id'):
            if not re.fullmatch(r'\d{4}-Q[1-4]',o['period']):bad_period+=1
            v=o['value'];unit=o['unit']
            if v is None and not o['status']:bad_null+=1
            if v is not None and (not isinstance(v,(int,float)) or not math.isfinite(v) or (v<0 and unit!='Percent change (year-on-year)') or (unit=='Percent rate' and v>100)):bad_number+=1
        if bad_period or bad_number or bad_null:failures.append('observation invariant failed')
        active_count=con.execute('SELECT COUNT(*) FROM active').fetchone()[0]
        expected_active=con.execute('SELECT COUNT(DISTINCT dataset) FROM releases').fetchone()[0]
        mismatched=con.execute('SELECT COUNT(*) FROM active a JOIN releases r ON a.release_id=r.id WHERE a.dataset<>r.dataset').fetchone()[0]
        empty_series=con.execute('SELECT COUNT(*) FROM series s WHERE NOT EXISTS(SELECT 1 FROM observations o WHERE o.release_id=s.release_id AND o.series_id=s.id)').fetchone()[0]
        if active_count!=expected_active or mismatched:failures.append('active release mapping inconsistent')
        if empty_series:failures.append('series without observations')
        for r in list_releases(db):
            cnt=con.execute('SELECT count(*) AS n,sum(value IS NULL) AS missing,min(period) AS first,max(period) AS last FROM observations WHERE release_id=?',(r['id'],)).fetchone()
            provenance='not_checked'
            if raw is not None:
                p=Path(raw)/Path(r['filename']).name
                if p.name!=r['filename'] or p.is_symlink() or not p.is_file():provenance='missing'
                elif p.stat().st_size!=r['bytes'] or file_sha(p)!=r['sha256']:provenance='mismatch'
                else:provenance='verified'
                if provenance!='verified':failures.append('raw '+provenance+': '+r['dataset'])
            if not r['source_url'].startswith('https://') or not r['licence_url'].startswith('https://') or not re.fullmatch(r'[0-9a-f]{64}',r['sha256']):failures.append('invalid provenance: '+r['dataset'])
            if not cnt['n'] or not r['series_count']:failures.append('empty release '+r['dataset'])
            details.append({'release_id':r['id'],'dataset':r['dataset'],'title':r['title'],'active':bool(r['active']),'published':r['published'],'series':r['series_count'],'observations':cnt['n'],'missing':cnt['missing'] or 0,'first':cnt['first'],'last':cnt['last'],'raw_status':provenance,'sha256':r['sha256'],'source_url':r['source_url']})
    return {'ok':not failures,'failures':failures,'database_integrity':integrity,'foreign_key_errors':fk,'bad_periods':bad_period,'bad_numbers':bad_number,'missing_status_errors':bad_null,'active_releases':active_count,'active_mapping_errors':mismatched+abs(active_count-expected_active),'empty_series':empty_series,'series':sum(r['series'] for r in details),'observations':sum(r['observations'] for r in details),'missing':sum(r['missing'] for r in details),'releases':details,'note':'A verified snapshot is not necessarily the latest available publication; missing cells are preserved.'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');p.add_argument('--verify-raw',action='store_true');a=p.parse_args();r=audit(a.db,ROOT/'data/raw' if a.verify_raw else None);print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r['ok'] else 1)
if __name__=='__main__':main()
