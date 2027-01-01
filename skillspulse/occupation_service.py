"""Separate, read-only point-in-time Census reference profile.

The quarterly catalogue, active release mapping, workspaces and maintenance schema
are not changed. A missing/changed reference file affects only this branch.
"""
from __future__ import annotations
import csv,hmac,io,re,sqlite3,threading
from pathlib import Path
from . import census_occupation as census
from .query_cache import snapshot_signature,SnapshotChanged
from .workspace_catalog import safe_cell

NAME='census-occupation.sqlite3'
RAW_NAME='figure-nz-census-occupation-region-sex-2023.csv'

class OccupationUnavailable(SnapshotChanged):pass
class OccupationConflict(RuntimeError):pass

class OccupationService:
    def __init__(self,db_path):
        self.path=Path(db_path).parent/NAME
        self.lock=threading.RLock()
        self.initial=self.signature()
        self.verified=False
    def signature(self):
        # This dataset is installed as an immutable, independent file. Never follow a
        # symlink, use a sidecar or auto-activate a file that appears after startup.
        try:
            if self.path.is_symlink() or not self.path.is_file() or any(Path(str(self.path)+suffix).exists() for suffix in ('-wal','-shm','-journal')):
                return None
            return snapshot_signature(self.path)
        except OSError:return None
    def changed(self):
        return self.initial is None or self.signature()!=self.initial
    def _read(self,fn,*args):
        # Freeze file identity for this local runtime; verify independently pinned
        # logical receipt once before serving any public profile bytes.
        with self.lock:
            if self.changed():raise OccupationUnavailable('reference data missing or changed; restart with verified release')
            if not self.verified:
                try:census.snapshot_info(self.path)
                except (ValueError,LookupError,OSError,sqlite3.Error) as exc:raise OccupationUnavailable('reference verification failed') from exc
                if self.changed():raise OccupationUnavailable('reference changed during verification')
                self.verified=True
            try:result=fn(self.path,*args)
            except ValueError:
                # Distinguish a malformed exact query from a corruption that might
                # preserve file length/mtime. Revalidation is independent of query.
                try:census.snapshot_info(self.path)
                except (ValueError,LookupError,OSError,sqlite3.Error) as exc:raise OccupationUnavailable('reference verification failed') from exc
                if self.changed():raise OccupationUnavailable('reference changed during read')
                raise
            if self.changed():raise OccupationUnavailable('reference changed during read')
            return result
    def catalog(self):
        return self._read(census.catalog)
    def profile(self,region,occupation):
        if not region or len(region)>120 or not re.fullmatch(r'[0-9]{4}',occupation):raise ValueError('exact region and occupation codes required')
        return self._read(census.profile,region,occupation)
    def compare(self,mode,fixed,selected):
        if mode not in {'occupation_across_regions','region_across_occupations'} or not fixed or len(fixed)>120 or not 2<=len(selected)<=6 or len(set(selected))!=len(selected) or any(not x or len(x)>120 for x in selected):raise ValueError('2–6 exact comparable scopes required')
        if mode=='occupation_across_regions' and not re.fullmatch(r'[0-9]{4}',fixed):raise ValueError('exact occupation code required')
        if mode=='region_across_occupations' and any(not re.fullmatch(r'[0-9]{4}',x) for x in selected):raise ValueError('exact occupation code required')
        return self._read(census.compare,mode,fixed,selected)
    def export(self,result,receipt):
        if not re.fullmatch(r'[a-f0-9]{64}',receipt) or not hmac.compare_digest(receipt,result['evidence_digest']):raise OccupationConflict('displayed occupation evidence changed; review again')
        rows=result.get('rows',[result])
        columns=['reference_date','region_code','region','occupation_code','occupation','value','unit','population','geographic_basis','sex','status','source_raw','source_title','source_url','download_url','source_sha256','licence','attribution','snapshot_format','snapshot_logical_sha256','profile_sha256','display_sha256','limitations']
        out=io.StringIO(newline='');writer=csv.writer(out);writer.writerow(columns)
        for r in rows:
            s=r['source'];region=r['region'];occ=r['occupation']
            shared=[r['reference_date'],region['code'],region['label'],occ['code'],occ['label'],r['value'],'Count of employed census usually resident people aged 15+','Employed census usually resident population aged 15+','Region of usual residence','Total sex',r['status'],r['raw_value'],s['title'],s['source_url'],s['download_url'],s['sha256'],s['licence_url'],s['attribution'],census.FORMAT,census.LOGICAL_SHA,r['evidence_digest'],result['evidence_digest'],'Census at 7 March 2023; moderate data quality, 16.3% imputation, randomly rounded, suppressed values unavailable. Not vacancies, current demand, salary or a time trend. Do not sum overlapping geographies.']
            writer.writerow(safe_cell(v) for v in shared)
        if self.changed():raise OccupationUnavailable('reference changed before export')
        return out.getvalue().encode('utf-8-sig')
