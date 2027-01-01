"""Deterministic review receipt and explicit activation/rollback for reviewed official data."""
from __future__ import annotations
import hashlib,hmac,json,os,shutil,sqlite3,tempfile
from contextlib import ExitStack,contextmanager
from pathlib import Path
from .db import connect,list_releases
from .evidence import canonical
from .import_data import file_sha
from .leases import FileLease,db_lease_path
from .quality import audit
from .refresh import deep_reconcile,reviewed_parsers,reconcile_release
from .insights import strict_json

FORMAT='skillspulse-reviewed-snapshot';VERSION=1;MAX_RECEIPT=512*1024

def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

def _paths(db,candidate):
    db,candidate=map(Path,(db,candidate))
    if db.is_symlink() or candidate.is_symlink():raise ValueError('snapshot symlink refused')
    db,candidate=db.resolve(),candidate.resolve()
    if db==candidate or not db.is_file() or not candidate.is_file() or os.path.samefile(db,candidate):raise ValueError('distinct existing current and candidate snapshots required')
    return db,candidate

def _no_sidecars(*paths):
    if any(Path(str(p)+suffix).exists() for p in paths for suffix in ('-wal','-shm','-journal')):raise ValueError('close database writers before review or activation')

@contextmanager
def _leases(*paths):
    with ExitStack() as stack:
        for lock in sorted({db_lease_path(p) for p in paths},key=str):stack.enter_context(FileLease(lock))
        yield

def snapshot(db):
    """Materialize only official release metadata/series/observations under the review lease."""
    releases={}
    with connect(db,read_only=True) as c:
        active={r['dataset']:r['release_id'] for r in c.execute('SELECT dataset,release_id FROM active')}
        for r in c.execute('SELECT * FROM releases'):
            releases[r['id']]={'dataset':r['dataset'],'meta':{k:r[k] for k in ('title','published','source_url','download_url','sha256','filename','licence_url','attribution','notes')},'series':{},'cells':{}}
        for r in c.execute('SELECT * FROM series'):
            releases[r['release_id']]['series'][r['id']]={'metric':r['metric'],'unit':r['unit'],'group':r['grp'],'adjustment':r['adjustment'],'label':r['label'],'dimensions':json.loads(r['dimensions']),'caveat':r['caveat']}
        for r in c.execute('SELECT * FROM observations'):
            releases[r['release_id']]['cells'][(r['series_id'],r['period'])]=(r['value'],r['status'],r['raw'])
    return {'active':active,'releases':releases}

def _series_key(s):return tuple(s.get(k) for k in ('metric','unit','group','adjustment'))+(s.get('dimensions'),)

def _release_diff(old,new):
    os,ns=old['series'],new['series'];oc,nc=old['cells'],new['cells'];common_s=set(os)&set(ns);incompatible={k for k in common_s if _series_key(os[k])!=_series_key(ns[k])};changed_metadata={k for k in common_s if os[k]!=ns[k]}
    common=set(oc)&set(nc);changed=[k for k in sorted(common) if oc[k]!=nc[k]];numeric=to_missing=from_missing=status_only=uncomparable=0;samples=[]
    for key in changed:
        a,b=oc[key],nc[key];sid,period=key
        if sid in incompatible:uncomparable+=1;continue
        if a[0] is None and b[0] is not None:from_missing+=1
        elif a[0] is not None and b[0] is None:to_missing+=1
        elif a[0] is not None and b[0] is not None and a[0]!=b[0]:numeric+=1
        else:status_only+=1
        if len(samples)<12:samples.append({'series':sid,'period':period,'unit':ns[sid]['unit'],'before':{'value':a[0],'status':a[1]},'after':{'value':b[0],'status':b[1]}})
    return {'added_series':len(set(ns)-set(os)),'removed_series':len(set(os)-set(ns)),'series_metadata_changes':len(changed_metadata),'incompatible_series':len(incompatible),'added_cells':len(set(nc)-set(oc)),'removed_cells':len(set(oc)-set(nc)),'changed_cells':len(changed),'revised_numeric_cells':numeric,'missing_to_value':from_missing,'value_to_missing':to_missing,'status_or_raw_only':status_only,'incompatible_changed_cells':uncomparable,'samples':samples}

def diff_snapshots(before,after):
    old,new=before['releases'],after['releases'];oi,ni=set(old),set(new);common=oi&ni;historical=[];changed_cells=0;discarded_cells=sum(len(old[r]['cells']) for r in oi-ni);discarded_series=sum(len(old[r]['series']) for r in oi-ni)
    for r in sorted(common):
        d=_release_diff(old[r],new[r]);meta_changed=old[r].get('meta')!=new[r].get('meta');changed_cells+=d['changed_cells'];discarded_cells+=d['removed_cells'];discarded_series+=d['removed_series']
        if meta_changed or any(d[k] for k in ('added_series','removed_series','series_metadata_changes','added_cells','removed_cells','changed_cells')):historical.append({'release_id':r,'release_metadata_changed':meta_changed,**d})
    active=[]
    for dataset in sorted(set(before['active'])|set(after['active'])):
        o=before['active'].get(dataset);n=after['active'].get(dataset);empty={'series':{},'cells':{}};d=_release_diff(old[o] if o else empty,new[n] if n else empty)
        if o!=n or any(d[k] for k in ('added_series','removed_series','series_metadata_changes','added_cells','removed_cells','changed_cells')):active.append({'dataset':dataset,'before_release':o,'after_release':n,**d})
    return {'added_release_ids':sorted(ni-oi),'removed_release_ids':sorted(oi-ni),'same_release_changes':historical,'changed_cells':changed_cells,'discarded_history_cells':discarded_cells,'discarded_history_series':discarded_series,'active_changes':active,'logical_change':bool(oi!=ni or historical or active),'note':'Active-vintage comparison uses exact series identifiers, quarter and compatible measurement; no summed counts or imputed values. Samples limited to 12 per changed release.'}

def _summary(result):
    return {'ok':result['ok'],'series':result['series'],'observations':result['observations'],'missing':result['missing'],'active_releases':result['active_releases'],'releases':[{'id':r['release_id'],'dataset':r['dataset'],'active':r['active'],'published':r['published'],'period_from':r['first'],'period_to':r['last'],'source_sha256':r['sha256'],'observations':r['observations']} for r in result['releases']]}

def reconcile_known_subset(db,raw):
    # A rollback may deliberately select an older, still-reviewed subset. Every retained release
    # must exactly match its pinned parser; never accept an unknown artifact by set inclusion alone.
    releases=list_releases(db);ids={r['id'] for r in releases};names={r['filename'] for r in releases};result=[]
    for fn,args in reviewed_parsers(raw):
        if Path(args[0]).name in names:result.append(reconcile_release(db,*fn(*args)))
    if not result or ids!={r['release_id'] for r in result}:raise ValueError('rollback includes an unreviewed or missing release')
    return result

def _review_locked(db,candidate,raw,purpose):
    if purpose not in {'activate','rollback'}:raise ValueError('review purpose must be activate or rollback')
    if purpose=='activate' and db.parent!=candidate.parent:raise ValueError('activation candidate must be in current database directory')
    _no_sidecars(db,candidate);before_sha=file_sha(db);after_sha=file_sha(candidate)
    candidate_audit=audit(candidate,raw)
    if not candidate_audit['ok']:raise ValueError('candidate fails reviewed raw/structural integrity')
    reconciled=deep_reconcile(candidate,raw) if purpose=='activate' else reconcile_known_subset(candidate,raw);after=snapshot(candidate)
    try:before=snapshot(db);before_audit=audit(db);current_readable=True;diff=diff_snapshots(before,after)
    except (sqlite3.Error,ValueError,KeyError,TypeError):before_audit=None;current_readable=False;diff=None
    _no_sidecars(db,candidate)
    if before_sha!=file_sha(db) or after_sha!=file_sha(candidate):raise ValueError('snapshot changed while under review; retry after closing writers')
    allowed=purpose=='rollback' or bool(current_readable and not diff['removed_release_ids'] and not diff['discarded_history_cells'] and not diff['discarded_history_series'])
    warnings=[]
    if not current_readable:warnings.append('Current snapshot is unreadable: no difference is asserted. Only explicit rollback from fully reviewed source is allowed; preserve damaged bytes.')
    elif purpose=='rollback' and (diff['removed_release_ids'] or diff['discarded_history_cells']):warnings.append('Rollback would omit newer published history from active file; current complete file will be preserved, but affected workspace references may become unverified.')
    if not allowed:warnings.append('Activation rejected because current snapshot is unreadable or candidate would discard published history.')
    body={'purpose':purpose,'allowed':allowed,'current_readable':current_readable,'current_sha256':before_sha,'candidate_sha256':after_sha,'current':_summary(before_audit) if before_audit is not None else None,'candidate':_summary(candidate_audit),'reconciled':reconciled,'diff':diff,'warnings':warnings,'authorization_note':'A review receipt is a deterministic integrity comparison, not an authorization signature. Activation or rollback must be explicitly requested with the unchanged receipt; no data is modified by review.'}
    return {'format':FORMAT,'version':VERSION,'review':body,'review_sha256':digest(body)}

def prepare_review(db,candidate,raw,purpose='activate'):
    db,candidate=_paths(db,candidate)
    with _leases(db,candidate):return _review_locked(db,candidate,Path(raw),purpose)

def write_review(path,receipt):
    path=Path(path)
    if path.is_symlink() or path.exists():raise ValueError('review output must be a new file')
    payload=json.dumps(receipt,ensure_ascii=False,allow_nan=False,indent=2).encode('utf-8')
    if len(payload)>MAX_RECEIPT:raise ValueError('review receipt too large')
    with path.open('xb') as f:f.write(payload);f.flush();os.fsync(f.fileno())

def read_review(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_RECEIPT:raise ValueError('invalid review receipt path/size')
    return strict_json(p.read_bytes())

def _validated_locked(db,candidate,raw,purpose,receipt):
    fresh=_review_locked(db,candidate,raw,purpose)
    if not isinstance(receipt,dict) or set(receipt)!={'format','version','review','review_sha256'} or receipt.get('format')!=FORMAT or receipt.get('version')!=VERSION or not isinstance(receipt.get('review_sha256'),str) or not hmac.compare_digest(receipt['review_sha256'],fresh['review_sha256']) or canonical(receipt)!=canonical(fresh):raise ValueError('review is stale or altered; prepare a new review')
    if not fresh['review']['allowed']:raise ValueError('review prohibits this operation')
    return fresh['review']

def _preserve_and_replace(db,source,preserve,review,consume):
    preserve=Path(preserve)
    if preserve.is_symlink() or preserve.exists():raise ValueError('preserve path must be unused')
    preserve=preserve.resolve()
    if preserve in {db,source} or not preserve.parent.is_dir():raise ValueError('distinct unused preservation path required')
    temp=None
    try:
        if consume:target=source
        else:
            fd,name=tempfile.mkstemp(prefix='.skillspulse-rollback-',suffix='.sqlite3',dir=db.parent);temp=Path(name)
            with os.fdopen(fd,'wb') as dest,source.open('rb') as src:shutil.copyfileobj(src,dest);dest.flush();os.fsync(dest.fileno())
            target=temp
        _no_sidecars(db,source,target)
        if file_sha(db)!=review['current_sha256'] or file_sha(source)!=review['candidate_sha256'] or file_sha(target)!=review['candidate_sha256']:raise ValueError('snapshot changed before replacement')
        with preserve.open('xb') as dest,db.open('rb') as src:shutil.copyfileobj(src,dest);dest.flush();os.fsync(dest.fileno())
        if file_sha(preserve)!=review['current_sha256'] or file_sha(db)!=review['current_sha256'] or file_sha(target)!=review['candidate_sha256']:raise ValueError('snapshot changed during preservation; original not overwritten')
        with target.open('r+b') as f:os.fsync(f.fileno())
        _no_sidecars(db,source,target);os.replace(target,db)
        return {'preserved_current_sha256':review['current_sha256'],'active_sha256':review['candidate_sha256'],'candidate_source_preserved':not consume,'backup':str(preserve),'audit':review['candidate']}
    finally:
        if temp is not None and temp.exists():temp.unlink()

def activate_reviewed(db,candidate,raw,backup,receipt):
    db,candidate=_paths(db,candidate)
    with _leases(db,candidate):
        review=_validated_locked(db,candidate,Path(raw),'activate',receipt)
        return {'activated':True,**_preserve_and_replace(db,candidate,backup,review,True)}

def rollback_reviewed(db,source,raw,preserve,receipt):
    db,source=_paths(db,source)
    with _leases(db,source):
        review=_validated_locked(db,source,Path(raw),'rollback',receipt)
        return {'rolled_back':True,**_preserve_and_replace(db,source,preserve,review,False)}
