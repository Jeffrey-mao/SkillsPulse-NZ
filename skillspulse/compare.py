"""Compare two to six published series on identical metric, dimensions, release and period."""
from __future__ import annotations
import csv,io,re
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
