from __future__ import annotations
import argparse,csv,hashlib,io,zipfile,datetime,urllib.request,urllib.parse,re,json,math
from pathlib import Path
from .db import Series,Observation,import_release
ROOT=Path(__file__).resolve().parents[1]
STATS_URL='https://www.stats.govt.nz/assets/Uploads/Business-employment-data/Business-employment-data-September-2026-quarter/Download-data/business-employment-data-september-2026-quarter.zip'
STATS_PAGE='https://www.stats.govt.nz/information-releases/business-employment-data-september-2026-quarter/'
STATS_HASH='7d35955a17e17a6cbf140af20afee91ebb2d712f638d6d79672dfe47cd344cc6'
STATS_MEMBER='machine-readable-business-employment-data-sep-2026-quarter.csv'
STATS_ATTR='This work is based on/includes Stats NZ’s data which are licensed by Stats NZ for reuse under the Creative Commons Attribution 4.0 International licence. SkillsPulse reformats the data and does not imply Stats NZ endorsement.'
LICENCE='https://creativecommons.org/licenses/by/4.0/'
STATS_HEADERS=['Series_reference','Period','Data_value','Suppressed','STATUS','UNITS','Magnitude','Subject','Group','Series_title_1','Series_title_2','Series_title_3','Series_title_4','Series_title_5']
GROUPS={'Industry by employment variable':'Industry','Region by employment variable':'Region','Territorial authority by employment variable':'Territorial authority','Age by employment variable':'Age','Sex by employment variable':'Sex'}
def file_sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def fetch_pinned(url,target,sha):
    target=Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if file_sha(target)!=sha:raise ValueError('existing file hash differs; never silently overwrite source artifact')
        return
    expected=urllib.parse.urlsplit(url)
    if expected.scheme!='https' or expected.hostname not in {'www.stats.govt.nz','www.mbie.govt.nz'}:raise ValueError('unapproved official source host')
    tmp=target.with_suffix(target.suffix+'.partial')
    if tmp.exists():raise ValueError('partial file remains; inspect/remove only the explicit temporary file then retry')
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'SkillsPulse-NZ/0.1 public statistical data retrieval','Accept':'application/zip,text/csv,application/octet-stream,*/*'})
        with urllib.request.urlopen(req,timeout=35) as res, tmp.open('xb') as out:
            final=urllib.parse.urlsplit(res.geturl())
            if final.scheme!='https' or final.hostname!=expected.hostname or res.status!=200:raise ValueError('unexpected source response')
            size=0
            while block:=res.read(65536):
                size+=len(block)
                if size>25_000_000:raise ValueError('source file too large')
                out.write(block)
        if file_sha(tmp)!=sha:raise ValueError('source hash differs from reviewed artifact; do not treat as approved release')
        tmp.rename(target)
    finally:
        if tmp.exists():tmp.unlink()
def quarter(s):
    m=re.fullmatch(r'(\d{4})\.(03|06|09|12)',s)
    if not m:raise ValueError('invalid Stats NZ quarter '+s)
    return f'{m[1]}-Q{int(m[2])//3}'
def parse_stats(path, *, expected_hash=STATS_HASH):
    p=Path(path)
    if file_sha(p)!=expected_hash:raise ValueError('Stats NZ source SHA mismatch')
    specs={}; obs=[]
    with zipfile.ZipFile(p) as z:
        if z.namelist()!=[STATS_MEMBER] or z.getinfo(STATS_MEMBER).file_size>15_000_000:raise ValueError('unexpected ZIP members or decompressed size')
        with z.open(STATS_MEMBER) as member:
            reader=csv.DictReader(io.TextIOWrapper(member,encoding='utf-8-sig',newline=''))
            if reader.fieldnames!=STATS_HEADERS:raise ValueError('Stats NZ schema changed')
            for r in reader:
                if None in r or any(x is None for x in r.values()):raise ValueError('invalid row width')
                metric,category,adjustment=r['Series_title_1'],r['Series_title_2'],r['Series_title_3']
                group=GROUPS.get(r['Group']); sid=r['Series_reference']
                if not group or not re.fullmatch(r'BDCQ\.[A-Z0-9]+',sid) or not category or r['Subject']!='Business Data Collection - BDC' or r['Series_title_4'] or r['Series_title_5'] or adjustment not in {'Actual','Seasonally adjusted','Trend'}:raise ValueError(f'unexpected series metadata {sid}')
                if metric=='Total earnings' and (r['UNITS'],r['Magnitude'])==('Value','6'):
                    unit='NZD million';caveat='Aggregate gross earnings, not individual pay or occupational salary. Use matching four-quarter sums for annual comparisons; quarter payment timing varies.'
                elif metric in {'Filled jobs','Filled jobs (workplace location based)'} and (r['UNITS'],r['Magnitude'])==('Number','0'):
                    unit='Filled jobs (count)';caveat='Paid jobs, not unique people, vacancies or job ads. Employee-location series are preferable for subnational change; workplace is a separate published measure.'
                else:raise ValueError(f'unexpected units {sid}')
                s=Series(sid,f'{category} · {metric} · {adjustment}',group,unit,adjustment,{group:category,'geography_basis':'workplace' if 'workplace location' in metric else 'employee' if group in {'Region','Territorial authority'} else 'not applicable','source_units':r['UNITS'],'magnitude':r['Magnitude']},metric,caveat)
                if sid in specs and specs[sid]!=s:raise ValueError('metadata changed within one series')
                specs[sid]=s
                raw=r['Data_value'];flag=r['STATUS'];suppressed=r['Suppressed']
                if flag not in {'F','R','C'} or suppressed not in {'','Y'}:raise ValueError('unknown source status')
                if suppressed=='Y':
                    if raw:raise ValueError('suppressed value unexpectedly numeric')
                    value=None;status=f'Suppressed ({flag})'
                elif not raw: value=None;status=f'Missing ({flag})'
                else:
                    value=float(raw)
                    if not math.isfinite(value) or value<0:raise ValueError('invalid source value')
                    status=flag
                obs.append(Observation(sid,quarter(r['Period']),value,status,raw))
    if len(specs)!=462 or len(obs)!=26833:raise ValueError('pinned release size changed unexpectedly')
    meta=dict(dataset='stats-bed',title='Business employment data: September 2026 quarter',published='2026-12-08',retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),source_url=STATS_PAGE,download_url=STATS_URL,attribution=STATS_ATTR,licence_url=LICENCE,sha256=expected_hash,filename=p.name,bytes=p.stat().st_size,notes='Official Stats NZ September 2026 release; includes revisions to prior periods. F final, R revised, C confidential; suppression is retained. Filled jobs count, gross earnings are NZD millions. Not a job vacancy measure or occupational salary. Historical seasonal/trend earnings may be available but newest earnings are actual; no invented region×industry combinations.')
    return meta,list(specs.values()),obs

MBIE_REPORT_HASH='c5d5e39f470f9afce22cd9836259c03f8e4c5a395db6111668248a2e6dd43cb6'
MBIE_REPORT_URL='https://www.mbie.govt.nz/dmsdocument/32739-jobs-online-quarterly-report-september-2026-pdf'
MBIE_PAGE='https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online'
MBIE_HEADERS=['period','dimension','category','value','unit','measure','adjustment','coverage','source_url','source_locator']
def parse_mbie_snapshot(path):
    p=Path(path)
    if file_sha(p)!=MBIE_REPORT_HASH:raise ValueError('MBIE reviewed report extract SHA mismatch')
    series=[]; obs=[]; categories=set(); groups={"national":"National","region":"Region","industry":"Industry","occupation":"Occupation"}
    with p.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=MBIE_HEADERS:raise ValueError('Unexpected MBIE snapshot schema')
        for r in reader:
            if None in r or any(x is None for x in r.values()) or r['period']!='2026Q3' or r['unit']!='percent' or r['measure']!='annual_change_in_all_vacancies_index' or r['adjustment']!='unadjusted' or r['coverage']!='published_report_snapshot' or r['source_url']!=MBIE_REPORT_URL:raise ValueError('invalid report observation')
            group=groups[r['dimension']];category=r['category'];key=(group,category)
            if not category or not r['source_locator'] or key in categories:raise ValueError('duplicate or incomplete report observation')
            categories.add(key);sid='report-'+hashlib.sha256((group+'|'+category).encode()).hexdigest()[:16];value=float(r['value'])
            caveat='Published report snapshot: annual unadjusted online advertisement index change, September 2025 to September 2026; not index level, vacancy count or historical trend. Extracted from indexed report text; see source locator.'
            series.append(Series(sid,f'{category} · Annual advertisement index change',group,'Percent change (year-on-year)','Unadjusted',{group:category,'coverage':'published report snapshot','source_locator':r['source_locator']},'Annual advertisement index change',caveat))
            obs.append(Observation(sid,'2026-Q3',value,'Report snapshot',r['value']))
    if {g:sum(1 for x in series if x.group==g) for g in groups.values()}!={'National':1,'Region':10,'Industry':9,'Occupation':8}:raise ValueError('unexpected report category counts')
    meta=dict(dataset='mbie-report-snapshot',title='MBIE Jobs Online · Sep 2026 annual change (report snapshot)',published='2026-11',retrieved='2026-12-31T12:23:52+00:00',source_url=MBIE_REPORT_URL,download_url=MBIE_REPORT_URL,attribution='Source: Ministry of Business, Innovation and Employment (MBIE), Jobs Online quarterly report – September 2026, Crown copyright 2026; values transcribed and reformatted into CSV. Report permits accurate, non-misleading reproduction with acknowledgement, excluding third-party material. No endorsement implied.',licence_url='https://www.mbie.govt.nz/copyright',sha256=MBIE_REPORT_HASH,filename=p.name,bytes=p.stat().st_size,notes='SHA identifies SkillsPulse reviewed derived CSV extract, not official raw CSV or PDF. Official raw CSV blocked by access challenge, not obtained. Only 28 published annual percentage changes from report Table 1 and Figures 2–4 via indexed text; visual PDF not available. No history, cross-tabs, detailed occupations or job counts. Annual growth only; small values volatile, regional definitions differ from Stats NZ.')
    return meta,series,obs

FIGURE_TABLES={
 'occupation': {'group':'Occupation','table':'lxpLv8IlJZcVpLKm','sha':'edbc81c0b00ce498220487841785e7ed59f0dcb81af51b0df799886761e9f8b9','rows':488,'series':8,'measure':'Volume of jobs advertised online in all industries and regions'},
 'region': {'group':'Region','table':'tPAKbVp6SURS9IX2','sha':'fc0c328eb1e58860d56387934e31ea37c1fa26aaf096b79ad0656ee15d9458aa','rows':610,'series':10,'measure':'Volume of jobs advertised online in all industries'},
 'skill': {'group':'Skill level','table':'LTIER6d4wjxFL01d','sha':'ae68aa658337fbf3f306e0d9b6d246f47b5bc45d9e5bf5b1733772f3621d29c1','rows':427,'series':7,'measure':'Volume of jobs advertised online in all industries and regions','has_code':False,'retrieved':'2026-12-31T20:36:27+00:00'},
 'industry': {'group':'Industry','table':'Z29JweRQL8OMc9d5','sha':'cbf501fe9d1923bfc709b29c23d8daffb5d6c1cd3ffa208dad56908063f3002f','rows':610,'series':10,'measure':'Volume of jobs advertised online in all regions','has_code':False,'retrieved':'2026-12-31T20:37:02+00:00'}
}
def parse_figure(path,kind):
    conf=FIGURE_TABLES[kind];p=Path(path);group=conf['group']
    if file_sha(p)!=conf['sha']:raise ValueError('reviewed Figure.NZ mirror SHA mismatch')
    headers=['Quarter',group]+([group+' Code'] if conf.get('has_code',True) else [])+['Measure','Value','Value Unit','Value Label','Null Reason'];series={};obs=[];base=set()
    with p.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=headers:raise ValueError('unexpected historic mirror schema')
        for r in reader:
            if None in r or any(x is None for x in r.values()) or r['Measure']!=conf['measure'] or r['Value Unit']!='number' or r['Value Label']!='Index (where Dec 2010 = 100)' or r['Null Reason']:raise ValueError('unexpected historical row')
            match=re.fullmatch(r'(\d{4}) Q([1-4])',r['Quarter']);category=r[group];code=r[group+' Code'] if conf.get('has_code',True) else category;value=float(r['Value']);sid='figure-'+hashlib.sha256((group+'|'+code).encode()).hexdigest()[:16]
            if not match or not category or not code or not math.isfinite(value) or value<0:raise ValueError('invalid mirror value')
            period=f'{match[1]}-Q{match[2]}';item=Series(sid,f'{category} · Advertisement volume index',group,'Index (Dec 2010 = 100)','Unadjusted',({group:category,'vintage':'2025-Q4'}|({'source_code':code} if conf.get('has_code',True) else {'source_label':category})),'Advertisement volume index','Historic MBIE December 2025 edition via Figure.NZ. Index, not vacancy counts. No 2026 values supplied; do not splice with newer annual-change report snapshot or compare to filled jobs.'+(' ANZSCO broad skill-level proxy, not skill keywords or certifications. Total skilled/unskilled overlap underlying categories; do not add indices.' if kind=='skill' else ' Industry groups self-selected by advertisers; source spelling preserved. Not ANZSIC industry equivalence.' if kind=='industry' else ''))
            if sid in series and series[sid]!=item:raise ValueError('mirror metadata changed')
            series[sid]=item;obs.append(Observation(sid,period,value,'Historical vintage',r['Value']))
            if period=='2010-Q4':
                if value!=100:raise ValueError('historical base is not 100')
                base.add(sid)
    if len(series)!=conf['series'] or len(obs)!=conf['rows'] or set(series)!=base:raise ValueError('mirror dimensions differ')
    for sid in series:
        o=[x for x in obs if x.series_id==sid]
        if len(o)!=61 or min(x.period for x in o)!='2010-Q4' or max(x.period for x in o)!='2025-Q4':raise ValueError('historic coverage differs')
    url='https://figure.nz/table/'+conf['table'];meta=dict(dataset='mbie-historical-'+kind,title='MBIE Jobs Online via Figure.NZ · '+group+' (2010 Q4–2025 Q4)',published='2026-01-30',retrieved=conf.get('retrieved','2026-12-31T12:25:59+00:00'),source_url=url,download_url=url+'/download',attribution='Source: Ministry of Business, Innovation, and Employment via Figure.NZ under CC BY 4.0. Original MBIE release December 2025; published January 30, 2026. SkillsPulse reformats labels/quarters, does not imply endorsement.',licence_url=LICENCE,sha256=conf['sha'],filename=p.name,bytes=p.stat().st_size,notes='Verified public Figure.NZ table download and table-specific CC BY 4.0. Original MBIE workbook itself not downloaded. Historical vintage December 2025, unadjusted index (Dec 2010=100), may be subsequently revised. No 2026 quarter index levels, counts, salary or cross-dimension joins; do not splice with later report snapshot.')
    return meta,list(series.values()),obs

def install_reviewed_small_sources(raw,reviewed=None):
    """Copy only explicitly licensed, exact checked-in small aggregate CSVs; no silent overwrite."""
    raw=Path(raw);reviewed=Path(reviewed) if reviewed else ROOT/'docs/reviewed-data';raw.mkdir(parents=True,exist_ok=True)
    files={'mbie-sep-2026-report-extract.csv':MBIE_REPORT_HASH}|{f'figure-{k}.csv':v['sha'] for k,v in FIGURE_TABLES.items()}
    for filename,sha in files.items():
        src=reviewed/filename;dst=raw/filename
        if not src.is_file() or file_sha(src)!=sha:raise ValueError('reviewed small source is missing or changed: '+filename)
        if dst.exists():
            if file_sha(dst)!=sha:raise ValueError('existing raw source differs: '+filename)
            continue
        with dst.open('xb') as out:out.write(src.read_bytes())
        if file_sha(dst)!=sha:raise ValueError('copied raw source differs: '+filename)

def main():
    ap=argparse.ArgumentParser(description='Import reviewed official government statistical artifacts');ap.add_argument('--db',type=Path,default=ROOT/'data/skillspulse.sqlite3');ap.add_argument('--stats-file',type=Path,default=ROOT/'data/raw/business-employment-data-september-2026-quarter.zip');ap.add_argument('--download',action='store_true');ap.add_argument('--lms-file',type=Path,default=ROOT/'data/raw/labour-market-statistics-september-2026-quarter.zip');ap.add_argument('--mbie-snapshot',type=Path,default=ROOT/'data/raw/mbie-sep-2026-report-extract.csv');args=ap.parse_args()
    from .lms import LMS_URL,LMS_HASH,parse_lms
    if args.download:
        install_reviewed_small_sources(ROOT/'data/raw')
        fetch_pinned(STATS_URL,args.stats_file,STATS_HASH)
        fetch_pinned(LMS_URL,args.lms_file,LMS_HASH)
    print(json.dumps(import_release(args.db,*parse_stats(args.stats_file)),ensure_ascii=False))
    if args.mbie_snapshot.exists():print(json.dumps(import_release(args.db,*parse_mbie_snapshot(args.mbie_snapshot)),ensure_ascii=False))
    for kind in FIGURE_TABLES:
        file=ROOT/'data/raw'/f'figure-{kind}.csv'
        if file.exists():print(json.dumps(import_release(args.db,*parse_figure(file,kind)),ensure_ascii=False))
    if args.lms_file.exists():print(json.dumps(import_release(args.db,*parse_lms(args.lms_file)),ensure_ascii=False))
    else:raise FileNotFoundError('Phase2 official LMS artifact missing; use --download or reviewed package')
if __name__=='__main__':main()
