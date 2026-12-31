"""Pinned, selected official September 2026 Stats NZ HLFS/QES series."""
from __future__ import annotations
import csv,io,zipfile,datetime,math,re
from pathlib import Path
from .db import Series,Observation
from .import_data import file_sha,quarter,STATS_ATTR,LICENCE
LMS_URL='https://www.stats.govt.nz/assets/Uploads/Labour-market-statistics/Labour-market-statistics-September-2026-quarter/Download-data/labour-market-statistics-september-2026-quarter.zip'
LMS_PAGE='https://www.stats.govt.nz/information-releases/labour-market-statistics-september-2026-quarter/'
LMS_HASH='97abb87d829a463fc3cc04dc5f7a001d690cd4564430c816fa52fa3e1b73cb6b'
LMS_FILENAME='labour-market-statistics-september-2026-quarter.zip'
MEMBER='labour-market-statistics-september-2026/lms-sep26qtr-tables.csv'
HEADERS=['Series_reference','Period','Data_value','STATUS','UNITS','MAGNTUDE','Subject','Group','Series_title_1','Series_title_2','Series_title_3','Series_title_4','Series_title_5']
REGIONS={'A':'Northland','B':'Auckland','C':'Waikato','D':'Bay of Plenty','E':"Gisborne / Hawke's Bay",'F':'Taranaki','H':'Manawatu - Whanganui','I':'Wellington','J':'Tasman / Nelson / Marlborough / West Coast','L':'Canterbury','N':'Otago','O':'Southland','X':'North Island','Y':'South Island','Z':'Total All Regional Councils'}
QES={'B':'Forestry and Mining','C':'Manufacturing','D':'Electricity, Gas, Water and Waste Services','E':'Construction','F':'Wholesale Trade','G':'Retail Trade','H':'Accommodation and Food Services','I':'Transport, Postal and Warehousing','J':'Information Media and Telecommunications','K':'Financial and Insurance Services','L':'Rental, Hiring and Real Estate Services','N':'Professional, Scientific, Technical, Administrative and Support Services','O':'Public Administration and Safety','P':'Education and Training','Q':'Health Care and Social Assistance','S':'Arts, Recreation and Other Services','Z':'Total All Industries'}
HLFS_METRICS={'F':'Unemployment rate','H':'Employment rate'}
EXPECTED={f'HLFQ.S1{k}3S':('National','New Zealand',m,'Seasonally adjusted','HLFS') for k,m in HLFS_METRICS.items()}
for k,m in HLFS_METRICS.items():
 for code,cat in REGIONS.items():EXPECTED[f'HLFQ.S2{k}3Q{code}']=('National' if code=='Z' else 'Region','New Zealand' if code=='Z' else cat,m,'Actual','HLFS')
for code,cat in QES.items():EXPECTED[f'QEMQ.SAA{code}9A']=('National' if code=='Z' else 'Industry','New Zealand' if code=='Z' else cat,'Average ordinary-time hourly earnings','Actual','QES')
for code,cat in {'G':'Public Sector','H':'Private Sector'}.items():EXPECTED[f'QEMQ.SAS{code}9A']=('Sector',cat,'Average ordinary-time hourly earnings','Actual','QES')

def parse_lms(path):
 p=Path(path)
 if file_sha(p)!=LMS_HASH:raise ValueError('official LMS archive SHA mismatch')
 specs={};obs=[];seen=set()
 with zipfile.ZipFile(p) as z:
  if MEMBER not in z.namelist() or z.getinfo(MEMBER).file_size!=289327878:raise ValueError('unexpected pinned flat CSV')
  with z.open(MEMBER) as raw:
   reader=csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''))
   if reader.fieldnames!=HEADERS:raise ValueError('LMS schema changed')
   for r in reader:
    sid=r['Series_reference']
    if sid not in EXPECTED:continue
    group,cat,metric,adjust,survey=EXPECTED[sid]
    if None in r or any(v is None for v in r.values()) or r['Series_title_2']!='Total Both Sexes' or r['Series_title_4'] or r['Series_title_5'] or r['MAGNTUDE']!='0':raise ValueError('Unexpected selected LMS row '+sid)
    if survey=='HLFS':
     expected_title='Unemployment Rate' if metric=='Unemployment rate' else 'Employment Rate'
     source_region='' if adjust=='Seasonally adjusted' else REGIONS[sid[-1]]
     source_group='Labour Force Status by Sex: Seasonally Adjusted' if adjust=='Seasonally adjusted' else 'Labour Force Status by Sex by Regional Council'
     if (r['UNITS'],r['Group'],r['Series_title_1'],r['Series_title_3'])!=('Percent',source_group,expected_title,source_region):raise ValueError('Unexpected HLFS metadata '+sid)
     unit='Percent rate'; caveat=('HLFS unemployment rate is unemployed as a share of the labour force.' if metric=='Unemployment rate' else 'HLFS employment rate is employed as a share of the working-age population aged 15 and over.')+' Household survey estimates, not a vacancy count.'+(' Actual (not seasonally adjusted) regional estimates have sampling uncertainty; compare same quarter across years. Combined regional groups cannot be split.' if adjust=='Actual' else ' National seasonally adjusted; do not directly compare with actual regional figures.')
    else:
     expected_cat=QES[sid[-3]] if sid.startswith('QEMQ.SAA') else cat
     source_group='Average Hourly Earnings by Industry (ANZSIC06) and Sex' if sid.startswith('QEMQ.SAA') else 'Average Hourly Earnings  by Sector and Sex'
     if (r['UNITS'],r['Group'],r['Series_title_1'],r['Series_title_3'])!=('Dollars',source_group,expected_cat,'Ordinary Time Hourly'):raise ValueError('Unexpected QES metadata '+sid)
     unit='NZD per hour';caveat='QES average ordinary-time hourly earnings (gross mean across covered jobs/businesses), actual not seasonally adjusted; excludes certain industries. Not individual pay, median, job offer, occupation salary or regional wage estimate. Industry group definitions may differ from other datasets.'
    s=Series(sid,f'{cat} · {metric} · {adjust}',group,unit,adjust,{group:cat,'survey':survey,'source_group':r['Group'],'source_title_1':r['Series_title_1'],'source_title_2':r['Series_title_2'],'source_title_3':r['Series_title_3'],'source_units':r['UNITS'],'magnitude':r['MAGNTUDE']},metric,caveat)
    if sid in specs and specs[sid]!=s:raise ValueError('LMS series metadata drift '+sid)
    specs[sid]=s;period=quarter(r['Period']);flag=r['STATUS'];v=r['Data_value']
    if flag not in {'FINAL','REVISED','CONFIDENTIAL'}:raise ValueError('Unknown LMS status '+flag)
    if flag=='CONFIDENTIAL' and v:raise ValueError('Confidential row includes a value')
    if not v:value=None;status=('Confidential' if flag=='CONFIDENTIAL' else 'Missing')+' ('+flag+')'
    else:
     value=float(v);status=flag
     if not math.isfinite(value) or value<0 or (unit=='Percent rate' and value>100):raise ValueError('invalid LMS value '+sid)
    if (sid,period) in seen:raise ValueError('duplicate LMS observation')
    seen.add((sid,period));obs.append(Observation(sid,period,value,status,v))
 if set(specs)!=set(EXPECTED):raise ValueError('missing expected LMS series '+str(set(EXPECTED)-set(specs)))
 anchors={'HLFQ.S1F3S':5.7,'HLFQ.S1H3S':66.4,'HLFQ.S2F3QC':6.3,'HLFQ.S2H3QC':63.8,'HLFQ.S2F3QZ':5.5,'QEMQ.SAAZ9A':44.86,'QEMQ.SASH9A':42.58,'QEMQ.SASG9A':53.14,'QEMQ.SAAJ9A':55.08,'QEMQ.SAAQ9A':48.26,'QEMQ.SAAC9A':41.65}
 by={(o.series_id,o.period):o.value for o in obs}
 for sid,v in anchors.items():
  if by.get((sid,'2026-Q3'))!=v:raise ValueError('LMS published anchor mismatch '+sid)
 meta=dict(dataset='stats-lms',title='Stats NZ Labour market statistics · September 2026 (selected HLFS & QES)',published='2026-11-04',retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),source_url=LMS_PAGE,download_url=LMS_URL,attribution=STATS_ATTR,licence_url=LICENCE,sha256=LMS_HASH,filename=p.name,bytes=p.stat().st_size,notes='Selected 51 official HLFS/QES series from the pinned September 2026 flat CSV; all other survey series intentionally excluded. National SA and actual regional rates (including grouped regions) are distinct. QES mean ordinary-time hourly gross earnings, actual national/industry/sector, not median or occupation pay. FINAL/REVISED/CONFIDENTIAL and blanks preserved; survey estimates and revisions apply. Latest June 2026 HLFS individual median hourly income is a separate annual release, not imported here.')
 return meta,list(specs.values()),obs
