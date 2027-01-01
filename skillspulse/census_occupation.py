"""Read-only, separately pinned historical 2023 Census occupation profile.

No quarterly series, job vacancies, salary or individual data is inferred.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,os,re,sqlite3,tempfile,urllib.request
from contextlib import closing
from pathlib import Path
from .evidence import canonical

SOURCE_SHA='d502ab394f2e3677adc969f9a71a7684aee5cddab7c0ba23ae23f8243e8388e5'
SOURCE_BYTES=7026737
LOGICAL_SHA='f68cbfaab0a694835ab4e00a5d83f87b61ea2834277e9cbd290d44d18c24c5e3'
SOURCE={
 'title':'Census - Usually resident population by region of usual residence, detailed occupation by sex 2023',
 'publisher':'Stats NZ via Figure.NZ',
 'source_url':'https://figure.nz/table/93JjK3JipxibN5z0',
 'download_url':'https://figure.nz/table/93JjK3JipxibN5z0/download',
 'licence_url':'https://creativecommons.org/licenses/by/4.0/',
 'attribution':'Source: Stats NZ 2023 Census, originally produced for the Ministry of Ethnic Communities; restructured by Figure.NZ and licensed CC BY 4.0. SkillsPulse selects original total-sex Count rows and excludes non-standard geography and total occupation categories. No endorsement implied.',
 'sha256':SOURCE_SHA,'bytes':SOURCE_BYTES,'reference_date':'2023-03-07','publication_date':None,
 'evidence_scope':'Employed census usually resident population aged 15 years and over; residence geography; source total sex (sex at birth); 4-digit ANZSCO occupation groups; original Count only.',
 'caveat_en':'Historical single-date Census snapshot, not current workforce, vacancies, skills-specific job demand or salaries. Counts use usual residence, not workplace; Census occupation quality rated moderate, 83.7% of occupation data from census forms and 16.3% imputed. Values randomly rounded for confidentiality; totals/categories may not add. Confidential cells are unavailable, never zero. Do not infer finer classifications or compare across years.',
 'caveat_zh':'2023 年人口普查单日期历史快照，不代表当前劳动力、岗位空缺、具体技能需求或薪资。地区按通常居住地，不是工作地点。职业数据质量为中等；83.7% 来自普查表，16.3% 经填补。数值经过随机舍入保护隐私，不应自行求和；保密数据不可用，并非零。不推断更细职业或跨年变化。',
}
COVERAGE={'record_count':6086,'numeric_count':5795,'missing_count':291,'region_count':17,'occupation_count':358}
HEADER=['Census year','Subject population','Age group','Region','Region Code','Occupation','Occupation Code','Sex','Unit','Value','Value Unit','Value Label','Null Reason']
REGIONS={
'Northland Region','Auckland Region','Waikato Region','Bay of Plenty Region','Gisborne Region',"Hawke's Bay Region",
'Taranaki Region','Manawatu-Wanganui Region','Wellington Region','West Coast Region','Canterbury Region','Otago Region','Southland Region','Tasman Region','Nelson Region','Marlborough Region','Total New Zealand'}
FIELDS=('region_code','region_label','occupation_code','occupation_label','value','raw_value','status')
SCHEMA_META='CREATE TABLE meta (document TEXT NOT NULL)'
SCHEMA_ROWS='CREATE TABLE profile (region_code TEXT NOT NULL, region_label TEXT NOT NULL, occupation_code TEXT NOT NULL, occupation_label TEXT NOT NULL, value INTEGER, raw_value TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY (region_code, occupation_code)) WITHOUT ROWID'
FORMAT='skillspulse-census-occupation-v1'
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()
def _meta():return {'format':FORMAT,'source':SOURCE,'coverage':COVERAGE,'logical_sha256':LOGICAL_SHA,'excluded':{'geography_code':'Area Outside Region','occupation_codes':['TOTAL','TOTAL Stated'],'sex':'Male/Tāne and Female/Wahine','unit':'Rate per 1000 employed'}}
def _sha(b):return hashlib.sha256(b).hexdigest()

def raw_records(path):
    p=Path(path)
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=SOURCE_BYTES:raise ValueError('Census raw source size or path mismatch')
    raw=p.read_bytes()
    if len(raw)!=SOURCE_BYTES or _sha(raw)!=SOURCE_SHA:raise ValueError('Census raw source checksum mismatch')
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
    if reader.fieldnames!=HEADER:raise ValueError('Census source header mismatch')
    rows=[];keys=set();raw_count=0
    for x in reader:
        raw_count+=1
        if set(x)!=set(HEADER) or any(v is None for v in x.values()) or [x[k] for k in HEADER[:3]]!=['2023','Employed census usually resident population','15-*']:raise ValueError('Census source identity mismatch')
        key=tuple(x[k] for k in ('Region Code','Occupation Code','Sex','Unit'))
        if key in keys:raise ValueError('duplicate Census source key')
        keys.add(key)
        if x['Sex']!='Total' or x['Unit']!='Count':continue
        if x['Region Code']=='Area Outside Region' or x['Occupation Code'] in {'TOTAL','TOTAL Stated'}:continue
        if x['Region Code'] not in REGIONS or not re.fullmatch('[1-8][0-9]{3}',x['Occupation Code']) or x['Value Unit']!='number' or x['Value Label']!='Number of people' or not x['Region'] or not x['Occupation']:raise ValueError('unexpected selected source dimensions')
        value=x['Value'];reason=x['Null Reason']
        if value:
            if reason or not re.fullmatch('[0-9]+',value):raise ValueError('invalid published Census count')
            count=int(value);status='published'
        else:
            if reason!='confidential':raise ValueError('unrecognised Census missing status')
            count=None;status='confidential'
        rows.append((x['Region Code'],x['Region'],x['Occupation Code'],x['Occupation'],count,value,status))
    if raw_count!=38880:raise ValueError('unexpected Census raw row count')
    rows.sort(key=lambda x:(x[0],x[2]))
    _validate_rows(rows)
    return rows

def _validate_rows(rows):
    regions={r[0]:r[1] for r in rows};occupations={r[2]:r[3] for r in rows}
    if set(regions)!=REGIONS or len(occupations)!=358 or len(rows)!=6086 or len({(x[0],x[2]) for x in rows})!=6086 or len(regions)*len(occupations)!=len(rows):raise ValueError('Census grid coverage mismatch')
    if sum(x[4] is not None for x in rows)!=5795 or digest(rows)!=LOGICAL_SHA:raise ValueError('Census logical snapshot checksum mismatch')
    return rows

def build(raw,db):
    """Generate only a new explicit destination, never replace an existing DB."""
    rows=raw_records(raw);db=Path(db)
    if db.exists() or db.is_symlink():raise FileExistsError('existing Census snapshot preserved')
    db.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.census-occupation-',suffix='.sqlite3',dir=db.parent);os.close(fd)
    try:
        with closing(sqlite3.connect(tmp)) as con,con:
            con.execute('PRAGMA journal_mode=DELETE')
            con.execute('PRAGMA page_size=4096')
            con.execute(SCHEMA_META);con.execute(SCHEMA_ROWS)
            con.execute('INSERT INTO meta VALUES (?)',(canonical(_meta()).decode(),))
            con.executemany('INSERT INTO profile VALUES (?,?,?,?,?,?,?)',rows)
        reconcile(tmp,raw)
        # A second check prevents replacing pre-existing data. Link uses atomic no-overwrite.
        os.link(tmp,db)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return snapshot_info(db)

def _read(db):
    p=Path(db)
    if p.is_symlink() or not p.is_file() or not 4096<=p.stat().st_size<=8*1024*1024:raise ValueError('Census snapshot unavailable or unsafe')
    with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as con:
        con.execute('PRAGMA query_only=ON');con.execute('PRAGMA trusted_schema=OFF')
        if con.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:raise ValueError('Census SQLite integrity mismatch')
        schema=con.execute("SELECT name,type,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
        if schema!=[('meta','table',SCHEMA_META),('profile','table',SCHEMA_ROWS)]:raise ValueError('Census snapshot schema mismatch')
        records=con.execute('SELECT document FROM meta LIMIT 2').fetchall()
        if records!=[(canonical(_meta()).decode(),)]:raise ValueError('Census snapshot metadata mismatch')
        rows=con.execute('SELECT '+','.join(FIELDS)+' FROM profile ORDER BY region_code,occupation_code LIMIT 6087').fetchall()
    return _validate_rows(rows)

def reconcile(db,raw):
    if raw_records(raw)!=_read(db):raise ValueError('Census source/snapshot reconciliation mismatch')
    return snapshot_info(db)

def snapshot_info(db):
    _read(db)
    return {'source':dict(SOURCE),'coverage':dict(COVERAGE),'logical_sha256':LOGICAL_SHA,'format':FORMAT}

def catalog(db):
    rows=_read(db)
    regions=sorted({(x[0],x[1]) for x in rows},key=lambda a:(a[0]=='Total New Zealand',a[1]))
    occupations=sorted({(x[2],x[3]) for x in rows})
    return {'source':dict(SOURCE),'coverage':dict(COVERAGE),'logical_sha256':LOGICAL_SHA,
      'regions':[{'code':code,'label':label} for code,label in regions],'occupations':[{'code':code,'label':label} for code,label in occupations]}

def _profile(row):
    rc,rl,oc,ol,n,raw,status=row
    result={'source':dict(SOURCE),'region':{'code':rc,'label':rl},'occupation':{'code':oc,'label':ol},'reference_date':SOURCE['reference_date'],'value':n,'raw_value':raw,'status':status}
    return result|{'evidence_digest':digest(result)}

def profile(db,region_code,occupation_code):
    if not isinstance(region_code,str) or region_code not in REGIONS or not isinstance(occupation_code,str) or not re.fullmatch('[1-8][0-9]{3}',occupation_code):raise ValueError('invalid Census occupation/region code')
    row=next((r for r in _read(db) if r[0]==region_code and r[2]==occupation_code),None)
    if row is None:raise LookupError('Census occupation unavailable')
    return _profile(row)

def compare(db,mode,fixed,selected):
    if mode not in ('occupation_across_regions','region_across_occupations') or not isinstance(fixed,str) or not isinstance(selected,list) or not 2<=len(selected)<=6 or not all(isinstance(x,str) for x in selected) or len(set(selected))!=len(selected):raise ValueError('invalid Census comparison selection')
    if mode=='occupation_across_regions':
        if not re.fullmatch('[1-8][0-9]{3}',fixed) or any(x not in REGIONS for x in selected):raise ValueError('invalid Census comparison code')
        pairs=[(x,fixed) for x in selected]
    else:
        if fixed not in REGIONS or any(not re.fullmatch('[1-8][0-9]{3}',x) for x in selected):raise ValueError('invalid Census comparison code')
        pairs=[(fixed,x) for x in selected]
    by={(r[0],r[2]):r for r in _read(db)}
    if any(pair not in by for pair in pairs):raise LookupError('Census comparison scope unavailable')
    rows=[_profile(by[pair]) for pair in pairs];numeric=sum(x['value'] is not None for x in rows)
    en='Same 2023 Census date, usual-residence geography and original total-sex count. Counts are rounded, not current job demand or vacancies. Confidential is unavailable. National and regional scopes overlap; do not sum or infer hidden values.'
    zh='同一 2023 年普查日期、通常居住地区及原始合计人数。人数经随机舍入，不是当前职位需求或空缺。保密数据不可用；全国及地区范围可能重叠，不可相加或推断隐藏数值。'
    result={'source':dict(SOURCE),'reference_date':SOURCE['reference_date'],'mode':mode,'fixed':fixed,'rows':rows,'coverage':{'selected_count':len(rows),'numeric_count':numeric,'missing_count':len(rows)-numeric},'warning_en':en,'warning_zh':zh}
    return result|{'evidence_digest':digest(result)}

class _PinnedDownload(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # The reviewed direct Figure.NZ CSV URL returned HTTP 200. A redirect is
        # a changed source workflow, not permission to contact another target.
        raise ValueError('Census source redirect refused')

def download(raw):
    """Explicit operator action; exact public source only, no overwrite or auto-update."""
    p=Path(raw)
    if p.exists() or p.is_symlink():raise FileExistsError('existing Census source preserved')
    with urllib.request.build_opener(_PinnedDownload()).open(SOURCE['download_url'],timeout=60) as response:
        if response.status!=200 or response.geturl()!=SOURCE['download_url'] or response.headers.get_content_type()!='text/csv':raise ValueError('unexpected Census download response')
        body=response.read(SOURCE_BYTES+1)
    if len(body)!=SOURCE_BYTES or _sha(body)!=SOURCE_SHA:raise ValueError('download bytes differ from reviewed Census source')
    p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.census-source-',suffix='.csv',dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(body);f.flush();os.fsync(f.fileno())
        raw_records(tmp)
        os.link(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {'source':dict(SOURCE),'downloaded':True}

def main():
    root=Path(__file__).resolve().parents[1]/'data'
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',nargs='?',choices=['download','build','reconcile'])
    flags=p.add_mutually_exclusive_group();flags.add_argument('--download',action='store_true');flags.add_argument('--build',action='store_true');flags.add_argument('--check',action='store_true')
    p.add_argument('--raw',default=root/'reference'/'figure-nz-census-occupation-region-sex-2023.csv');p.add_argument('--db',default=root/'census-occupation.sqlite3')
    a=p.parse_args();flag='download' if a.download else 'build' if a.build else 'reconcile' if a.check else None
    if a.action and flag:p.error('choose only one action')
    action=a.action or flag
    if not action:p.print_help();return
    result=download(a.raw) if action=='download' else build(a.raw,a.db) if action=='build' else reconcile(a.db,a.raw)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
