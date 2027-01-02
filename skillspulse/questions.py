"""Local deterministic English/Chinese statistical questions, with conservative refusal."""
from __future__ import annotations
import re,unicodedata
from .query_cache import list_releases,catalog,trend

METRICS={
 'Unemployment rate':('stats-lms',['unemployment rate','jobless rate','失业率']),
 'Employment rate':('stats-lms',['employment rate','就业率']),
 'Average ordinary-time hourly earnings':('stats-lms',['average ordinary time hourly earnings','average ordinary-time hourly earnings','average ordinary time hourly wage','average hourly earnings','average hourly wage','mean hourly earnings','mean hourly wage','平均普通工时时薪','普通工时平均时薪','平均每小时时薪','平均时薪']),
 'Filled jobs':('stats-bed',['filled jobs','filled job count','paid jobs','已填补岗位数','已填补岗位','就业岗位数']),
 'Total earnings':('stats-bed',['total gross earnings','aggregate gross earnings','total earnings','总工资收入','工资总额','总收入']),
 'Advertisement volume index':('historical',['job advertisement index','online job ads index','advertisement volume index','jobs online index','advertised jobs index','招聘广告量指数','招聘广告指数']),
 'Annual advertisement index change':('mbie-report-snapshot',['annual advertisement index change','annual job ads change','annual job advertisement change','job ads annual change','招聘广告年度变化','招聘广告同比变化','招聘广告同比','招聘指数年度变化'])}
# Public labels only; no user information. Exact aliases supplement the actual catalog.
ALIASES={'new zealand':'New Zealand','nz':'New Zealand','national':'New Zealand','nationwide':'New Zealand','新西兰':'New Zealand','全国':'New Zealand','waikato':'Waikato','怀卡托':'Waikato','怀卡托地区':'Waikato','奥克兰':'Auckland','惠灵顿':'Wellington','坎特伯雷':'Canterbury','基督城':'Christchurch City','汉密尔顿':'Hamilton City','hamilton':'Hamilton City','christchurch':'Christchurch City','北地':'Northland','丰盛湾':'Bay of Plenty','塔拉纳基':'Taranaki','奥塔哥':'Otago','南地':'Southland','内尔森':'Nelson','吉斯伯恩':'Gisborne','霍克斯湾':"Hawke's Bay",'专业人员':'Professionals','经理':'Managers','销售人员':'Sales workers','制造业':'Manufacturing','建筑业':'Construction','医疗保健和社会援助':'Health Care and Social Assistance','医疗保健':'Health Care and Social Assistance','信息媒体和电信':'Information Media and Telecommunications'}
ALIASES.update({'高技能':'Highly skilled','熟练技能':'Skilled','半熟练技能':'Semi-skilled','低技能':'Low skilled','无技能':'Unskilled','总熟练技能':'Total skilled','总非熟练技能':'Total unskilled','会计':'Accounting','信息技术':'IT','酒店旅游':'Hospitalty','hospitality':'Hospitalty','医疗行业':'Health','教育行业':'Education'})
NATIONAL={'new zealand','total new zealand','total industry','all industries','all sectors','total','total all industries'}
ADJUST={'Seasonally adjusted':['seasonally adjusted','seasonal adjusted','季节调整','季调'],'Actual':['not seasonally adjusted','unadjusted','actual','未季调','未调整','实际值','实际'],'Trend':['trend estimate','trend value','趋势估计','趋势值']}
FILLER_EN=r'\b(?:what|is|are|was|were|the|a|an|of|for|in|at|on|as|latest|current|now|please|show|tell|me|give|data|figure|value|number|report|quarter|region|rate|sector|industry|nationally|today|from|to|how|much|according|stats|statistics|market|official|published|and)\b'
FILLER_ZH=['请问','请告诉我','告诉我','帮我查一下','帮我查询','查询','查看','查一下','请给我','给我','是多少','怎么样','多少','最新','目前','现在','的','在','地区','区域','报告','数据','情况']
REASONS={
 'unsafe':('This is a read-only statistical query. SQL, instructions, personal records, or commands are unsupported.','仅支持只读统计问题，不支持SQL、指令、私有记录或命令。'),
 'metric':('Please ask for one supported published indicator. Median pay, individual/occupation salary, live vacancies, forecasts and unsupported metrics are not available.','请只查询一个支持的已发布指标。暂不提供中位薪资、个人或职业薪资、实时空缺数、预测及不支持的指标。'),
 'period':('Specify a calendar quarter, for example 2026 Q3, or ask for the latest published observation. No annual estimate or forecast is inferred.','请指定日历季度（如2026 Q3）或最新已发布观测，不推断全年数值或未来数据。'),
 'source':('The requested publisher or survey does not provide this exact indicator in the loaded datasets. No other publisher is substituted.','请求的机构或调查在本地数据中没有该指标；不会偷偷改用其他来源。'),
 'scope':('The requested scope or breakdown is ambiguous or not in the published series. Ask for one supported national, region, industry or occupation series.','该范围或分类不明确，或官方没有对应系列。请只查询一个已发布的全国、地区、行业或职业系列。'),
 'adjustment':('The requested adjustment is not published for this indicator and scope.','该指标及范围没有所请求的调整口径。'),
 'unavailable':('No observation is published in the requested quarter; the latest available observation is never substituted.','指定季度没有发布观测；不会用最新值替代。'),
 'missing':('The official observation is suppressed or missing. It is not zero and is not backfilled.','该官方观测被保密抑制或缺失，不等于零，不会补值。')}

def problem(code,selection=None,source=None,observation=None):
    status='missing' if code=='missing' else 'unavailable' if code in {'unavailable','adjustment'} else 'unsupported'
    en,zh=REASONS[code]
    return {'status':status,'reason':code,'message_en':en,'message_zh':zh,'selection':selection,'source':source,'observation':observation,'comparisons':{}}

def normalize(s):return unicodedata.normalize('NFKC',s).casefold().replace('’',"'").strip()
def patterns(phrase):
    p=re.escape(normalize(phrase)).replace(r'\ ',r'\s+')
    if re.search('[a-z0-9]',phrase,flags=re.I) and not re.search('[\u4e00-\u9fff]',phrase):p=r'(?<![a-z0-9])'+p+r'(?![a-z0-9])'
    return p

def remove_phrases(text,pairs):
    """Longest phrase first; retain all unique claimed labels, never fuzzy-match."""
    found=[]
    for alias,value in sorted(pairs,key=lambda p:len(p[0]),reverse=True):
        text,n=re.subn(patterns(alias),' ',text)
        if n:found.append(value)
    return text,list(dict.fromkeys(found))

def quarter_back(period,n):
    y,q=map(int,period.split('-Q'));x=y*4+q-1-n
    return f'{x//4}-Q{x%4+1}'

def parse_period(text):
    quarters=[]
    marker="__skillspulse_quarter__"
    if marker in text:return text,None,False
    placeholder=" "+marker+" "
    def add(m):quarters.append(f'{m[1]}-Q{m[2]}');return placeholder
    text=re.sub(r'(?<!\d)(\d{4})\s*[- ]?q\s*([1-4])(?!\d)',add,text)
    def reverse(m):quarters.append(f'{m[2]}-Q{m[1]}');return placeholder
    text=re.sub(r'(?<![a-z0-9])q\s*([1-4])\s+(\d{4})(?!\d)',reverse,text)
    ordinals={'first':1,'second':2,'third':3,'fourth':4}
    def verbal(m):quarters.append(f'{m[2]}-Q{ordinals[m[1]]}');return placeholder
    text=re.sub(r'(?<![a-z0-9])(first|second|third|fourth)\s+quarter\s+(?:of\s+)?(\d{4})(?!\d)',verbal,text)
    def cn(m):quarters.append(f'{m[1]}-Q'+str('一二三四'.find(m[2])+1 if m[2] in '一二三四' else int(m[2])));return placeholder
    text=re.sub(r'(\d{4})\s*年?\s*第?\s*([一二三四1-4])\s*(?:个)?\s*季度',cn,text)
    def month(m):quarters.append(f'{m[1]}-Q'+str(int(m[2])//3));return placeholder
    text=re.sub(r'(\d{4})\s*年\s*(3|6|9|12)\s*月(?:季度)?',month,text)
    months={'march':1,'june':2,'september':3,'december':4,'mar':1,'jun':2,'sep':3,'sept':3,'dec':4}
    def en(m):quarters.append(f'{m[2]}-Q{months[m[1]]}');return placeholder
    text=re.sub(r'\b(march|june|september|december|mar|jun|sep|sept|dec)\s+(\d{4})\b',en,text)
    # A dated point is not the answer to an open-ended interval.
    # Keep the marker until range grammar is checked, then restore the normal whitespace.
    if quarters and re.search(r'\b(?:from|since|between)\s+(?:the\s+)?'+marker+r'\b|\b'+marker+r'\s+(?:to|through|until|till|onwards?)\b|\b'+marker+r'\s+(?:and|or)\s+(?:now|today|present|current|latest)\b|'+marker+r'\s*[-–—]\s*(?:the\s+)?(?:now|today|present|current|latest)\b|(?:从|自)\s*'+marker+r'|'+marker+r'\s*(?:至今|到现在|到今天|至现在|至今天)',text):return text,None,False
    text=text.replace(marker,' ')
    if len(quarters)>1 or re.search(r'\b\d{4}\b|\d{4}\s*年|next\s+(year|quarter)|forecast|predict|未来|明年|预测|季度末',text):return text,None,False
    return text,quarters[0] if quarters else None,True

def source_data(r):return {k:r[k] for k in ('id','dataset','title','published','retrieved','source_url','download_url','attribution','licence_url','sha256','filename','notes')}

def answer(db,question):
    if not isinstance(question,str) or not question.strip() or len(question)>400:return problem('metric')
    text=normalize(question)
    if re.search(r'[;`{}<>\[\]\\]|--|/\*|\*/|\b(?:select|insert|update|delete|drop|union|pragma|attach|exec|password|secret|system prompt|ignore|instructions|private records)\b|无视|忽略|系统提示|数据库密码|隐私记录',text):return problem('unsafe')
    if re.search(r'\b(?:median|minimum|salary|salaries|vacancies|vacancy count|job openings|forecast|predict)\b|中位|最低工资|个人薪资|职业薪资|岗位薪资|薪水|实时空缺|预测',text):return problem('metric')
    text,metrics=remove_phrases(text,[(a,k) for k,(_,aliases) in METRICS.items() for a in aliases])
    if len(metrics)!=1:return problem('metric')
    metric=metrics[0];dataset=METRICS[metric][0]
    # Interpret publisher/survey qualifiers before aliases such as NZ (geography).
    # A source explicitly requested by the reader must not be silently replaced.
    text,period,valid=parse_period(text)
    text,sources=remove_phrases(text,[('statistics new zealand','stats'),('stats new zealand','stats'),('stats nz','stats'),('新西兰统计局','stats'),('hlfs','hlfs'),('qes','qes'),('mbie','mbie'),('figure.nz','figure')])
    allowed={'stats-bed':{'stats'},'stats-lms':{'stats','qes'} if metric=='Average ordinary-time hourly earnings' else {'stats','hlfs'},'historical':{'mbie','figure'},'mbie-report-snapshot':{'mbie'}}[dataset]
    if any(source not in allowed for source in sources):return problem('source')
    if not valid:return problem('period')
    text,adjusts=remove_phrases(text,[(a,k) for k,aliases in ADJUST.items() for a in aliases])
    if len(adjusts)>1:return problem('adjustment')
    # Catalog is trusted versioned statistical data, not interpreted as instructions.
    releases=[r for r in list_releases(db) if r['active'] and (r['dataset'].startswith('mbie-historical-') if dataset=='historical' else r['dataset']==dataset)]
    candidates=[]
    for r in releases:
        for s in catalog(db,r['id']):
            if s['metric']==metric:candidates.append((r,s))
    if not candidates:return problem('metric')
    names={}
    for _,s in candidates:
        label=s['dimensions'].get(s['grp'])
        if isinstance(label,str) and label.strip():names[normalize(label)]=label
    aliases=dict(ALIASES)
    for k,v in names.items():
        if k not in aliases:aliases[k]='New Zealand' if k in NATIONAL else v
    for k in NATIONAL:aliases.setdefault(k,'New Zealand')
    text,scopes=remove_phrases(text,list(aliases.items()))
    # Source/adjustment words are controlled; residual terms (e.g. doctor, London, future) must be refused.
    text=re.sub(r'\b(?:hlfs|qes|stats nz|stats new zealand|statistics new zealand|mbie|figure\.nz)\b',' ',text)
    text=re.sub(FILLER_EN,' ',text)
    for f in sorted(FILLER_ZH,key=len,reverse=True):text=text.replace(f,' ')
    text=re.sub(r'[\s?？,，。!！:：.()（）-]+','',text)
    if text or len(scopes)>1:return problem('scope')
    scope=scopes[0] if scopes else 'New Zealand'
    def matches(s):
        d=s['dimensions'];v=d.get(s['grp'])
        if not isinstance(v,str):return False
        if scope=='New Zealand':return normalize(v) in NATIONAL
        return normalize(v)==normalize(scope)
    subset=[(r,s) for r,s in candidates if matches(s)]
    if not subset:return problem('scope')
    # National total indicator excludes redundant demographic totals. Prefer explicit National group then Industry total.
    if scope=='New Zealand':
        if any(s['grp']=='National' for _,s in subset):subset=[(r,s) for r,s in subset if s['grp']=='National']
        elif any(s['grp']=='Industry' for _,s in subset):subset=[(r,s) for r,s in subset if s['grp']=='Industry']
    adjust=adjusts[0] if adjusts else ('Seasonally adjusted' if metric in {'Unemployment rate','Employment rate','Filled jobs'} and scope=='New Zealand' else 'Actual')
    if metric in {'Advertisement volume index','Annual advertisement index change'} and (not adjusts or adjust=='Actual'):adjust='Unadjusted'
    subset=[(r,s) for r,s in subset if s['adjustment']==adjust]
    if not subset:return problem('adjustment')
    if len(subset)!=1:return problem('scope')
    r,ser=subset[0];data=trend(db,r['id'],ser['id']);observations=data['observations'];obs=next((o for o in observations if o['period']==period),None) if period else observations[-1]
    selection={'metric':metric,'scope':scope,'group':ser['grp'],'label':ser['label'],'adjustment':adjust,'adjustment_defaulted':not adjusts,'scope_defaulted':not scopes,'requested_period':period or 'latest published','unit':ser['unit'],'series_id':ser['id'],'release_id':r['id'],'dimensions':ser['dimensions'],'caveat':ser['caveat']}
    src=source_data(r)
    if obs is None:return problem('unavailable',selection,src)
    if obs['value'] is None:return problem('missing',selection,src,obs)
    by={o['period']:o for o in observations};comp={}
    if metric not in {'Total earnings','Annual advertisement index change'}:
        periods=[('year_on_year',4)] if adjust in {'Actual','Unadjusted'} else [('quarter_on_quarter',1),('year_on_year',4)]
        for name,n in periods:
            prev=by.get(quarter_back(obs['period'],n))
            if prev is None or prev['value'] is None:continue
            if ser['unit']=='Percent rate':change=obs['value']-prev['value'];unit='percentage points'
            elif prev['value']!=0:change=(obs['value']/prev['value']-1)*100;unit='percent'
            else:continue
            comp[name]={'period':prev['period'],'value':prev['value'],'status':prev['status'],'change':round(change,5),'unit':unit}
    elif metric=='Total earnings' and adjust=='Actual':
        recent=[by.get(quarter_back(obs['period'],n)) for n in range(4)];prior=[by.get(quarter_back(obs['period'],n)) for n in range(4,8)]
        if all(o is not None and o['value'] is not None for o in recent+prior):
            a=sum(o['value'] for o in recent);b=sum(o['value'] for o in prior)
            if b:comp['four_quarter_year_on_year']={'period':prior[0]['period'],'value':round(b,5),'current_four_quarter_sum':round(a,5),'change':round((a/b-1)*100,5),'unit':'percent','method':'sum of four matching actual quarters'}
    return {'status':'ok','selection':selection,'source':src,'observation':obs,'comparisons':comp,'message_en':'Exact published series; deterministic numerical lookup, no generated figures or prediction.','message_zh':'已发布的确切统计系列；确定性数值查询，不生成数字或预测。'}

def make_report(a):
    # Only structured fields from the controlled query output, never raw user prompt.
    lines=['# SkillsPulse NZ — Statistical query report','','Status: '+a['status'],a.get('message_en',''),a.get('message_zh','')]
    s=a.get('selection');o=a.get('observation');r=a.get('source')
    if s:
        lines+=['','## Interpreted query',f"Indicator: {s['metric']}",f"Scope: {s['scope']} ({s['group']})",f"Adjustment: {s['adjustment']}"+(' (default)' if s['adjustment_defaulted'] else ''),f"Requested period: {s['requested_period']}",f"Source series ID: {s['series_id']}",f"Unit: {s['unit']}",f"Interpretation: {s['caveat']}"]
    if o:lines+=['','## Published observation',f"Period: {o['period']}",f"Value: {o['value'] if o['value'] is not None else 'not available'}",f"Source status: {o['status']}",f"Original source cell: {o['raw']}"]
    if a['comparisons']:
        lines+=['','## Same-series comparisons']
        for k,v in a['comparisons'].items():
            if k=='four_quarter_year_on_year':
                # Explicitly distinguish summed actual quarters from the headline single observation.
                lines.append(f"- {k}: sum of four matching actual quarters ending {o['period']}: {v['current_four_quarter_sum']} {s['unit']}; four quarters ending {v['period']}: {v['value']} {s['unit']}; change {v['change']:+.5f} {v['unit']}.")
            else:lines.append(f"- {k}: {v['change']:+.5f} {v['unit']} against {v['period']} (comparison value {v['value']} {s['unit']}, source status {v['status']})")
    if r:lines+=['','## Evidence',r['title'],f"Published: {r['published']}",f"Source: {r['source_url']}",f"Source file: {r['download_url']}",f"Artifact SHA-256: {r['sha256']}",f"Licence: {r['licence_url']}",r['attribution'],r['notes']]
    return '\n\n'.join(lines)+'\n'
