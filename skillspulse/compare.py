"""Compare two to six published series on identical metric, dimensions, release and period."""
from __future__ import annotations
import re
from .query_cache import list_releases,trend
from .questions import source_data

def compare(db,release,ids,period=None):
    if not 2<=len(ids)<=6 or len(set(ids))!=len(ids) or not all(re.fullmatch(r'[A-Za-z0-9._-]{1,100}',i) for i in ids):raise ValueError('select 2–6 unique series')
    if period and not re.fullmatch(r'\d{4}-Q[1-4]',period):raise ValueError('invalid quarter')
    r=next((x for x in list_releases(db) if x['id']==release),None)
    if not r:raise LookupError('unknown release')
    rows=[trend(db,release,i) for i in ids];first=rows[0]['series']
    def key(s):return (s['metric'],s['grp'],s['unit'],s['adjustment'],s['dimensions'].get('geography_basis'),s['dimensions'].get('survey'))
    if any(key(row['series'])!=key(first) for row in rows):raise ValueError('incomparable series')
    # Overlapping regional aggregates (e.g. North Island vs individual councils) remain comparable as rates,
    # not additive. Results explicitly prohibit aggregation and population interpretation.
    periods=set.intersection(*(set(o['period'] for o in row['observations']) for row in rows))
    if not period:period=max(periods) if periods else None
    out=[]
    for row in rows:
        s=row['series'];obs=next((o for o in row['observations'] if o['period']==period),None)
        out.append({'id':s['id'],'label':s['dimensions'].get(s['grp'],s['label']),'value':obs['value'] if obs else None,'status':obs['status'] if obs else 'Not published for requested quarter','caveat':s['caveat']})
    index_warning_en=' Relative indices compare changes against each category’s own base, not counts or rankings of absolute demand.' if first['metric']=='Advertisement volume index' else ''
    index_warning_zh=' 相对指数仅用于比较各类相对自身基期的变化，不能据此排名实际招聘需求或计算岗位数量。' if first['metric']=='Advertisement volume index' else ''
    return {'release':source_data(r),'period':period,'metric':first['metric'],'group':first['grp'],'unit':first['unit'],'adjustment':first['adjustment'],'rows':out,'available_periods':sorted(periods,reverse=True),'warning_en':'Same release, group, adjustment, unit and requested quarter. Missing values are not zero. Categories may overlap: do not sum. Occupation advertising is not skills-specific data, vacancy counts or individual pay.'+index_warning_en,'warning_zh':'同一发布版本、统计分类、调整口径、单位和季度。缺失不是零；分类可能重叠，不可相加。职业广告指标不是具体技能需求、空缺数量或个人薪资。'+index_warning_zh}
