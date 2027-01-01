"""Independent evidence panels, not a statistical join or occupation forecast.

Only exact reviewed geographic matches and original observation periods are used.
The national BED total is a separate all-industry measure; regional BED uses
employee location, not Census usual residence or workplace geography.
"""
from __future__ import annotations
import csv,html,hmac,io,re
from urllib.parse import urlsplit
from .evidence import decorate,digest
from .query_cache import list_releases,catalog,trend
from .questions import source_data
from .workspace_catalog import safe_cell
from .occupation_service import OccupationConflict,OccupationUnavailable
from .census_occupation import LOGICAL_SHA

WARNINGS={
'en':'No cross-source comparison, subtraction, ratio, ranking or join is valid here. Census counts are employed usual residents in a selected occupation on 7 March 2023. Later indicators are all-occupation aggregates with their own periods, units, populations and geography. They do not establish current occupation counts, vacancies, labour shortage, hiring demand or individual salary. Missing is not zero; no substitute geography or earlier observation is used.',
'zh':'这里不进行跨来源比较、差值、比率、排名或关联统计。普查为2023年3月7日所选职业的通常居住就业人口；随后指标覆盖全部职业，具有独立时期、单位、总体与地理口径。不据此断言当前职业人数、空缺、劳动力短缺、招聘需求或个人薪酬。缺失不是零；不替换地区或退回更早观测。'}
METRICS=(
 ('unemployment','stats-lms','Unemployment rate','Actual','Percent rate','Unemployment rate','失业率','HLFS labour force, all occupations; this is a survey rate, not an occupation count.','HLFS 劳动力总体，所有职业；调查比率，不是职业人数。'),
 ('employment','stats-lms','Employment rate','Actual','Percent rate','Employment rate','就业率','HLFS working-age population, all occupations; this is a survey rate, not an occupation count.','HLFS 劳动年龄人口，所有职业；调查比率，不是职业人数。'),
 ('filled_jobs','stats-bed','Filled jobs','Actual','Filled jobs (count)','Paid filled jobs','已填补带薪岗位','BED paid jobs, not unique people. Regional series use employee location; the national series is Total Industry. Neither matches Census occupation counts.','BED 带薪岗位，并非独立人数。地区口径为雇员所在地，全国为全部行业，均不等同普查职业人数。'),
 ('advertisements','mbie-report-snapshot','Annual advertisement index change','Unadjusted','Percent change (year-on-year)','Annual job-ad index change','招聘广告指数年度变化','MBIE Jobs Online published annual change in online advertisement index, all occupations. Not an index level, vacancy count or occupation-specific demand.','MBIE Jobs Online 发布的网络招聘广告指数同比变化（所有职业），不是指数水平、空缺数量或具体职业需求。'))
REGION_LABELS={
 'Northland Region':'Northland','Auckland Region':'Auckland','Waikato Region':'Waikato','Bay of Plenty Region':'Bay of Plenty','Gisborne Region':'Gisborne',"Hawke's Bay Region":"Hawke's Bay",'Taranaki Region':'Taranaki','Manawatu-Wanganui Region':'Manawatu-Whanganui','Wellington Region':'Wellington','West Coast Region':'West Coast','Canterbury Region':'Canterbury','Otago Region':'Otago','Southland Region':'Southland','Tasman Region':'Tasman','Nelson Region':'Nelson','Marlborough Region':'Marlborough','Total New Zealand':'New Zealand'}

def target(mid,region):
    if region=='Total New Zealand':
        return ('Industry','Total Industry') if mid=='filled_jobs' else ('National','Total New Zealand' if mid=='advertisements' else 'New Zealand')
    name=REGION_LABELS[region]
    if mid in ('employment','unemployment') and region=='Manawatu-Wanganui Region':name='Manawatu - Whanganui'
    return 'Region',name

def context(db,occupation,region,code,peer):
    # Validate the Census input with the existing independent verified reader.
    profile=occupation.profile(region,code)
    comp=occupation.compare('occupation_across_regions',code,[region,peer]) if peer else None
    if comp and comp['rows'][0]['evidence_digest']!=profile['evidence_digest']:raise OccupationUnavailable('reference selection changed')
    geos=[profile['region']]+([comp['rows'][1]['region']] if comp else [])
    releases=list_releases(db);out=[]
    for geo in geos:
        for mid,dataset,metric,adjust,unit,label,label_zh,warn,warn_zh in METRICS:
            group,scope=target(mid,geo['code'])
            row={'region':geo,'metric_id':mid,'label':label,'label_zh':label_zh,'source':None,'series':None,'observation':None,'status':'source_missing','warning_en':warn,'warning_zh':warn_zh,'expected_scope':scope,'expected_unit':unit,'expected_adjustment':adjust}
            # Single active source per dataset, no fallback to alternative releases or vintages.
            candidates=[r for r in releases if r['dataset']==dataset]
            if len(candidates)==1:
                r=candidates[0];row['source']=source_data(r)
                matches=[s for s in catalog(db,r['id']) if s['metric']==metric and s['grp']==group and s['adjustment']==adjust and s['unit']==unit and s['dimensions'].get(group)==scope and
                         (mid!='filled_jobs' or s['dimensions'].get('geography_basis')==('not applicable' if group=='Industry' else 'employee')) and
                         (mid not in ('employment','unemployment') or s['dimensions'].get('survey')=='HLFS')]
                row['status']='scope_unavailable'
                if len(matches)==1:
                    s=matches[0];t=trend(db,r['id'],s['id']);series=t['series'];observation=max(t['observations'],key=lambda x:x['period'],default=None)
                    row.update(series=series,observation=observation,status='published' if observation and observation['value'] is not None else 'unavailable')
            if row['status']=='scope_unavailable':
                row['warning_en']+=' No exact scope in the reviewed source; a pooled region is not substituted.'
                row['warning_zh']+=' 已审核来源没有精确地理口径；不采用合并地区替代。'
            elif row['status']=='source_missing':
                row['warning_en']+=' No unique reviewed release available.'
                row['warning_zh']+=' 没有唯一的已审核发布版本。'
            elif row['status']=='unavailable':
                row['warning_en']+=' Latest selected observation unavailable; no earlier value substituted.'
                row['warning_zh']+=' 最近发布观测不可用；不退回更早数值。'
            row['evidence_digest']=digest(row);out.append(row)
    if occupation.changed():raise OccupationUnavailable('reference changed during context review')
    return decorate({'historical':{'profile':profile,'compare':comp},'context':out,'warnings':WARNINGS})

def records(result):
    hist=result['historical'];profiles=hist['compare']['rows'] if hist['compare'] else [hist['profile']]
    for p in profiles:
        s=p['source'];yield {'block':'historical_census','scope':p['region']['label'],'occupation':p['occupation']['code']+' '+p['occupation']['label'],'metric':'Employed census usually resident population aged 15+','period':p['reference_date'],'value':p['value'],'unit':'Count of people','adjustment':'Not applicable','geography':'Region of usual residence; total sex','status':p['status'],'source_status':p['status'],'source_raw':p['raw_value'],'source_title':s['title'],'publisher':s['publisher'],'source_url':s['source_url'],'download_url':s['download_url'],'source_sha256':s['sha256'],'licence':s['licence_url'],'attribution':s['attribution'],'published':s['publication_date'],'source_key':p['occupation']['code'],'logical_sha256':LOGICAL_SHA,'warning_en':s['caveat_en'],'warning_zh':s['caveat_zh'],'evidence_sha256':p['evidence_digest']}
    for row in result['context']:
        s=row['source'] or {};t=row['series'] or {};o=row['observation'] or {}
        dim=t.get('dimensions',{});geography=dim.get('geography_basis') or ('HLFS regional council / national scope' if row['metric_id'] in ('unemployment','employment') and t else 'Published MBIE regional / national scope' if t else 'Exact requested scope unavailable')
        yield {'block':'later_aggregate_context','scope':row['region']['label'],'occupation':'All occupations (not occupation-specific)','metric':row['label'],'period':o.get('period'),'value':o.get('value'),'unit':t.get('unit'),'adjustment':t.get('adjustment'),'geography':geography,'status':row['status'],'source_status':o.get('status'),'source_raw':o.get('raw'),'source_title':s.get('title'),'publisher':('Stats NZ' if s.get('dataset','').startswith('stats-') else 'MBIE' if s else None),'source_url':s.get('source_url'),'download_url':s.get('download_url'),'source_sha256':s.get('sha256'),'licence':s.get('licence_url'),'attribution':s.get('attribution'),'published':s.get('published'),'source_key':t.get('id'),'source_locator':dim.get('source_locator'),'release_id':s.get('id'),'warning_en':row['warning_en']+' '+t.get('caveat',''),'warning_zh':row['warning_zh'],'evidence_sha256':row['evidence_digest']}

FIELDS=['block','scope','occupation','metric','period','value','unit','adjustment','geography','status','source_status','source_raw','publisher','source_title','published','release_id','source_key','source_locator','source_url','download_url','source_sha256','licence','attribution','logical_sha256','warning_en','warning_zh','evidence_sha256','display_sha256','interpretation_en','interpretation_zh']

def export(result,receipt,fmt):
    if not re.fullmatch('[a-f0-9]{64}',receipt) or not hmac.compare_digest(result['evidence_digest'],receipt):
        raise OccupationConflict('displayed context changed; review again')
    rows=list(records(result))
    if fmt=='csv':
        out=io.StringIO(newline='');w=csv.writer(out);w.writerow(FIELDS)
        for row in rows:
            row=row|{'display_sha256':receipt,'interpretation_en':WARNINGS['en'],'interpretation_zh':WARNINGS['zh']}
            w.writerow(safe_cell(row.get(k)) for k in FIELDS)
        return out.getvalue().encode('utf-8-sig')
    if fmt!='html':raise ValueError('invalid context export')
    h=lambda v:html.escape(str(v if v is not None else 'Unavailable'),quote=True)
    def link(v):
        if v and urlsplit(v).scheme=='https' and urlsplit(v).netloc:return '<a href="'+h(v)+'" rel="noreferrer">'+h(v)+'</a>'
        return h(v)
    style="""body{font:15px/1.45 system-ui,sans-serif;color:#15372c;max-width:960px;margin:24px auto;padding:20px}h1{font-size:30px;line-height:1.15;border-top:6px solid #146b52;padding-top:16px}h2{border-bottom:2px solid #91baaa;color:#165b45;margin-top:22px}article{border-bottom:1px solid #bcd4c8;padding:8px 0;overflow-wrap:anywhere}p{margin:4px 0}.context{padding:10px;background:#ecf5f0;border-left:4px solid #146b52}.meta,.source{font-size:12px;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse;margin:8px 0}th,td{padding:6px;text-align:left;border-bottom:1px solid #c8d9d1;vertical-align:top;overflow-wrap:anywhere}th{background:#edf5f0}tr{break-inside:avoid}caption{text-align:left;font-weight:bold}h2,h3,caption{break-after:avoid}@page{size:A4;margin:12mm}@media print{body{margin:0;padding:0;font-size:9.5pt;line-height:1.3}.meta,.source{font-size:8pt}.context{padding:6px}h2{margin-top:12px}h1{font-size:22pt}th,td{padding:4px}thead{display:table-header-group}article{break-inside:avoid}section.appendix{break-before:page}}"""
    out=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>SkillsPulse NZ workforce evidence brief</title><style>'+style+'</style></head><body><header><p>SKILLSPULSE NZ · REVIEWED LOCAL EVIDENCE</p><h1>Workforce evidence brief</h1><p lang="zh-CN">职业与地区劳动力证据简报</p><p class="context">'+h(WARNINGS['en'])+'<br><span lang="zh-CN">'+h(WARNINGS['zh'])+'</span></p><p class="meta">Display SHA-256: '+h(receipt)+'</p></header><main>']
    sources={};notes={};references=[]
    for i,r in enumerate(rows,1):
        sourcekey=r.get('source_sha256') or 'unavailable'
        if sourcekey not in sources:sources[sourcekey]=(f'S{len(sources)+1}',r)
        sid=sources[sourcekey][0]
        warning=(r['warning_en'],r['warning_zh'])
        if warning not in notes:notes[warning]=f'N{len(notes)+1}'
        references.append((i,r,sid,notes[warning]))
    for block,title in [('historical_census','1. Historical occupation evidence — Census 2023'),('later_aggregate_context','2. Later aggregate indicators — independent context')]:
        out.append('<section><h2>'+h(title)+'</h2><table><caption>'+('Census · employed usual residents aged 15+' if block=='historical_census' else 'All occupations · no occupation-specific inference')+'</caption><thead><tr><th scope="col">Scope / measurement</th><th scope="col">Period / adjustment</th><th scope="col">Original value / unit</th><th scope="col">Source status / references</th></tr></thead><tbody>')
        for i,r,sid,nid in (x for x in references if x[1]['block']==block):
            value=r['value'];display='Unavailable'
            # Keep exact source numeric precision; integer display only where number has no decimal.
            if isinstance(value,(int,float)):display=format(int(value),',d') if float(value).is_integer() else str(value)
            if value is None:display='Unavailable (not zero)'
            out.append('<tr><td><strong>'+h(r['scope'])+'</strong><br>'+h(r['occupation'] if block=='historical_census' else r['metric'])+'</td><td>'+h(r['period'])+'<br>'+h(r['adjustment'])+'</td><td><strong>'+h(display)+'</strong><br>'+h(r['unit'])+'</td><td>'+h(r['status'])+' · '+h(r.get('source_status'))+'<br>R'+str(i)+' / '+sid+' / '+nid+'</td></tr>')
        out.append('</tbody></table></section>')
    out.append('<section class="appendix"><h2>3. Interpretation, provenance and exact observations</h2><p>References R identify observations, S identify original sources, N identify interpretation notes. Each row retains its own geography, scope and period. The companion CSV retains the full original evidence fields.</p><h3>Interpretation notes</h3>')
    for (en,zh),nid in notes.items():out.append('<p><strong>'+nid+'</strong> '+h(en)+'<br><span lang="zh-CN">'+h(zh)+'</span></p>')
    out.append('<h3>Source register</h3>')
    for sid,r in sources.values():
        out.append('<article><strong>'+sid+' · '+h(r.get('publisher'))+' · '+h(r.get('source_title'))+'</strong><p class="source">Publication: '+h(r.get('published'))+' · Release: '+h(r.get('release_id'))+'<br>Original source: '+link(r.get('source_url'))+'<br>Download: '+link(r.get('download_url'))+'<br>Licence: '+link(r.get('licence'))+' · '+h(r.get('attribution'))+'<br>Source SHA-256: '+h(r.get('source_sha256'))+('</p><p class="source">Logical snapshot SHA-256: '+h(r['logical_sha256']) if r.get('logical_sha256') else '')+'</p></article>')
    out.append('<h3>Observation register</h3><table><caption>Exact row evidence digests and original identifiers</caption><thead><tr><th scope="col">Row / source</th><th scope="col">Original series / code / locator</th><th scope="col">Geography / raw value</th><th scope="col">Evidence SHA-256</th></tr></thead><tbody>')
    for i,r,sid,nid in references:
        out.append('<tr><td>R'+str(i)+' / '+sid+' / '+nid+'<br>'+h(r['scope'])+'</td><td>'+h(r.get('source_key'))+'<br>'+h(r.get('source_locator'))+'</td><td>'+h(r['geography'])+'<br>'+h(r.get('source_raw'))+'</td><td class="meta">'+h(r['evidence_sha256'])+'</td></tr>')
    out.append('</tbody></table></section>')
    return (''.join(out)+'</main></body></html>').encode('utf-8')
