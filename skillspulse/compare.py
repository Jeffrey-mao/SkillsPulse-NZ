"""Compare two to six published series on identical metric, dimensions, release and period."""
from __future__ import annotations
import csv,io,re
from decimal import Decimal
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
    out=[];published_count=0
    for row in rows:
        s=row['series'];obs=next((o for o in row['observations'] if o['period']==period),None)
        published_count+=int(obs is not None)
        out.append({'id':s['id'],'label':s['dimensions'].get(s['grp'],s['label']),'value':obs['value'] if obs else None,'status':obs['status'] if obs else 'Not published for requested quarter','caveat':s['caveat']})
    numeric_count=sum(row['value'] is not None for row in out)
    status=('no_common' if period is None else 'not_common' if period not in periods else
            'complete' if numeric_count==len(ids) else 'partial' if numeric_count else 'no_numeric')
    coverage={'status':status,'selected_count':len(ids),'published_count':published_count,'numeric_count':numeric_count}
    coverage_note_en,coverage_note_zh={
        'complete':('All selected series have a published numeric value for this quarter.','全部所选指标在该季度都有已发布数值。'),
        'partial':('Common published quarter, but one or more source values are missing or suppressed. Missing is not zero.','共同发布季度，但部分来源数值缺失或保密。缺失不是零。'),
        'no_numeric':('Common published quarter, but none of the selected series has a numeric value.','共同发布季度，但所选指标均无可用数值。'),
        'not_common':('This requested quarter is not published for all selected series; do not compare incomplete values. No fallback to a different quarter was made.','所请求季度并非全部所选指标的共同发布季度，不应对比不完整数值。未自动改用其他季度。'),
        'no_common':('No shared published quarter was found.','未找到共同发布季度。')
    }[status]
    index_warning_en=' Relative indices compare changes against each category’s own base, not counts or rankings of absolute demand.' if first['metric']=='Advertisement volume index' else ''
    index_warning_zh=' 相对指数仅用于比较各类相对自身基期的变化，不能据此排名实际招聘需求或计算岗位数量。' if first['metric']=='Advertisement volume index' else ''
    return {'release':source_data(r),'period':period,'metric':first['metric'],'group':first['grp'],'unit':first['unit'],'adjustment':first['adjustment'],'rows':out,'available_periods':sorted(periods,reverse=True),'coverage':coverage,'coverage_note_en':coverage_note_en,'coverage_note_zh':coverage_note_zh,'warning_en':'Same release, group, adjustment, unit and requested quarter. Missing values are not zero. Categories may overlap: do not sum. Occupation advertising is not skills-specific data, vacancy counts or individual pay.'+index_warning_en,'warning_zh':'同一发布版本、统计分类、调整口径、单位和季度。缺失不是零；分类可能重叠，不可相加。职业广告指标不是具体技能需求、空缺数量或个人薪资。'+index_warning_zh}


def _spreadsheet_cell(value):
    # Reviewed source text remains untrusted as a spreadsheet expression.
    # Keep real numeric cells numeric, including negative values; null stays blank.
    if value is None:return ''
    if type(value) in (int,float):return value
    value=str(value)
    return "'" + value if value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n')) else value


def comparison_csv(result, verified):
    # Retain the original columns and order for existing CSV consumers, then
    # append provenance/coverage fields. All rows refer to this exact result.
    out=io.StringIO(newline='');writer=csv.writer(out)
    writer.writerow(['release','series','scope','period','value','unit','metric','adjustment','status','source_url','source_sha256','licence','attribution',
                     'release_id','published','group','source_filename','source_download_url','evidence_sha256','export_verification',
                     'comparison_status','selected_count','published_count','numeric_count','caveat','coverage_note_en','coverage_note_zh','warning_en','warning_zh'])
    r=result['release'];coverage=result['coverage']
    for row in result['rows']:
        writer.writerow(map(_spreadsheet_cell,[r['title'],row['id'],row['label'],result['period'],row['value'],result['unit'],result['metric'],result['adjustment'],row['status'],
            r['source_url'],r['sha256'],r['licence_url'],r['attribution'],r['id'],r['published'],result['group'],r['filename'],r['download_url'],
            result['evidence_digest'],'matched_display' if verified else 'unbound_recomputed',coverage['status'],coverage['selected_count'],coverage['published_count'],coverage['numeric_count'],
            row['caveat'],result['coverage_note_en'],result['coverage_note_zh'],result['warning_en'],result['warning_zh']]))
    return out.getvalue().encode('utf-8-sig')

def compare_change(db,release,ids,start,end):
    """Observed endpoint difference, never an interpolated time-series trend.

    Both dates must be actual observation-record quarters for all selected series.
    The existing single-quarter comparison and its saved evidence remain unchanged.
    """
    if not all(isinstance(q,str) and re.fullmatch(r'\d{4}-Q[1-4]',q) for q in (start,end)) or start>=end:
        raise ValueError('select two distinct ordered common quarters')
    earlier=compare(db,release,ids,start);later=compare(db,release,ids,end)
    if start not in earlier['available_periods'] or end not in later['available_periods']:
        raise ValueError('both quarters must be common published observation periods')
    unit=earlier['unit']
    if unit in {'Percent rate','Percent change (year-on-year)'}:
        delta_unit,delta_unit_zh='percentage points','个百分点'
        unit_note_en='A difference between reported percentages is expressed in percentage points, not percentage growth.'
        unit_note_zh='所发布百分比的差值使用百分点，非百分比增长率。'
        if unit=='Percent change (year-on-year)':
            unit_note_en+=' These are differences between reported annual change rates, not cumulative growth.'
            unit_note_zh+=' 这是已发布同比变化率之间的差值，非累计增长。'
    elif unit=='Index (Dec 2010 = 100)':
        delta_unit,delta_unit_zh='index points','指数点'
        unit_note_en='Relative index point changes are against each category’s own base, not absolute demand, vacancy counts or rankings.'
        unit_note_zh='相对指数点变化基于各类别自身基期，并非实际需求、职位空缺数量或绝对排名。'
    else:
        delta_unit=unit;delta_unit_zh={'Filled jobs (count)':'岗位数（个）','NZD million':'百万新西兰元','NZD per hour':'新西兰元/小时'}.get(unit,unit)
        unit_note_en='The difference is in the original measurement unit, not a percentage growth rate.'
        unit_note_zh='差值使用原始统计单位，非百分比增长率。'
        if earlier['metric']=='Total earnings':
            unit_note_en+=' These are two reported quarterly totals, not four-quarter annual earnings.'
            unit_note_zh+=' 这是两个已发布单季度收入总额，非四季度全年收入。'
    rows=[]
    for first,last in zip(earlier['rows'],later['rows']):
        before,after=first['value'],last['value']
        delta=None if before is None or after is None else float(Decimal(str(after))-Decimal(str(before)))
        if delta==0:delta=0.0
        rows.append({'id':first['id'],'label':first['label'],'start_value':before,'end_value':after,'start_status':first['status'],'end_status':last['status'],
                     'delta':delta,'delta_status':'observed_difference' if delta is not None else 'missing_source_value','caveat':first['caveat']})
    pairs=sum(row['delta'] is not None for row in rows)
    status='complete' if pairs==len(rows) else 'partial' if pairs else 'no_numeric_pairs'
    coverage={'status':status,'selected_count':len(rows),'start_numeric_count':sum(r['start_value'] is not None for r in rows),
              'end_numeric_count':sum(r['end_value'] is not None for r in rows),'paired_numeric_count':pairs}
    coverage_note_en,coverage_note_zh={
        'complete':('All selected series have numeric source values at both endpoints.','所有所选指标在起止季度均有来源数值。'),
        'partial':('Some series are missing or suppressed at one or both endpoints; their differences remain blank.','部分指标在起止季度之一或两者缺失或保密，差值保持为空。'),
        'no_numeric_pairs':('No selected series has numeric values at both endpoints; no differences are calculated.','没有所选指标在起止季度均有数值，故不计算差值。')
    }[status]
    warning_en='Observed endpoint arithmetic (later minus earlier), not annualised, not a forecast, and does not establish causality or statistical significance. Missing is not zero. Same release, group, metric, unit and adjustment; categories may overlap, do not sum. '+unit_note_en
    warning_zh='仅计算起止季度观测值的算术差（后期减前期），未年化，不是预测，也不证明因果或统计显著效果。缺失不是零。同一发布版本、统计分类、指标、单位和调整口径；分类可能重叠，不可相加。'+unit_note_zh
    if earlier['adjustment'].lower() in {'actual','unadjusted','not seasonally adjusted'}:
        warning_en+=' These are not seasonally adjusted; seasonal variation can affect the observed difference.'
        warning_zh+=' 该口径未经季节调整，季节性变化可能影响观测差值。'
        if start[-1]!=end[-1]:
            warning_en+=' Different quarters of the year are selected; prefer the same quarter across years for seasonal comparisons.'
            warning_zh+=' 所选季度在一年中的位置不同；进行季节性比较时，优先使用不同年份的同一季度。'
    elapsed=(int(end[:4])-int(start[:4]))*4+int(end[-1])-int(start[-1])
    return {'release':earlier['release'],'start':start,'end':end,'elapsed_quarters':elapsed,'metric':earlier['metric'],'group':earlier['group'],'unit':unit,
            'adjustment':earlier['adjustment'],'delta_unit':delta_unit,'delta_unit_zh':delta_unit_zh,'rows':rows,'coverage':coverage,
            'coverage_note_en':coverage_note_en,'coverage_note_zh':coverage_note_zh,'warning_en':warning_en,'warning_zh':warning_zh}


def comparison_change_csv(result):
    # The only API route for this separate CSV requires the current displayed
    # digest and both exact endpoints. Missing stays blank; negative numerics
    # remain numeric, unlike formula-like source text.
    out=io.StringIO(newline='');writer=csv.writer(out)
    writer.writerow(['release','series','scope','start_period','end_period','elapsed_quarters','start_value','start_status','end_value','end_status','delta','delta_unit',
                     'delta_status','value_unit','metric','group','adjustment','release_id','published','source_url','source_download_url','source_filename','source_sha256',
                     'licence','attribution','evidence_sha256','export_verification','coverage_status','selected_count','start_numeric_count','end_numeric_count',
                     'paired_numeric_count','caveat','coverage_note_en','coverage_note_zh','warning_en','warning_zh'])
    r=result['release'];c=result['coverage']
    for row in result['rows']:
        writer.writerow(map(_spreadsheet_cell,[r['title'],row['id'],row['label'],result['start'],result['end'],result['elapsed_quarters'],row['start_value'],row['start_status'],
            row['end_value'],row['end_status'],row['delta'],result['delta_unit'],row['delta_status'],result['unit'],result['metric'],result['group'],result['adjustment'],
            r['id'],r['published'],r['source_url'],r['download_url'],r['filename'],r['sha256'],r['licence_url'],r['attribution'],result['evidence_digest'],'matched_display',
            c['status'],c['selected_count'],c['start_numeric_count'],c['end_numeric_count'],c['paired_numeric_count'],row['caveat'],
            result['coverage_note_en'],result['coverage_note_zh'],result['warning_en'],result['warning_zh']]))
    return out.getvalue().encode('utf-8-sig')
