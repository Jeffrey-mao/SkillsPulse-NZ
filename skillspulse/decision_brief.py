"""Deterministic analyst exports. No generated recommendations or ranking."""
from __future__ import annotations
import csv,html,io,re
from .workspace import sha
from .workspace_catalog import safe_cell
from .watch import evaluate
from .query_cache import list_releases,trend

def publisher(dataset):
    return ('Stats NZ' if dataset.startswith('stats-') else
            'MBIE via Figure.NZ' if dataset.startswith('mbie-historical-') else
            'MBIE' if dataset=='mbie-report-snapshot' else 'See source attribution')

def source_fields(s):
    return {'publisher':publisher(s['dataset']),'release_id':s['id'],'release_title':s['title'],'published':s['published'],'source_url':s['source_url'],'source_sha256':s['sha256'],'licence':s['licence_url'],'attribution':s['attribution']}

def coverage(n,total):
    return 'complete' if n==total else 'partial' if n else 'no_numeric'

def records(workspace,boards,rules):
    """Reverify each pinned reference; watch endpoints are separately evaluated."""
    board_groups=[];watch_groups=[]
    sources={r['id']:r for r in list_releases(workspace.db)}
    for board in boards['boards']:
        items=[]
        for i in board['items']:
            x=workspace._verify(i);ref=i['ref'];e=x['evidence']
            base={'workspace':board['name'],'board_id':board['id'],'record_id':i['id'],'record_kind':ref['kind'],'endpoint':'','quarter':ref['period'],'evidence_sha256':i['digest'],'saved_at':i['created_at']}
            if not e:
                # Preserve one unresolved row per selected series, never assert numbers or source metadata.
                rows=[base|{'series_id':sid,'release_id':ref['release'],'verification':'unverified','coverage':'unverified','selected_count':len(ref['series']),'numeric_count':0,'source_status':'Reference not reverified','warning_en':'Pinned source evidence unavailable or changed; no value asserted.','warning_zh':'原始证据未重新核验；不提供数值。'} for sid in ref['series']]
            else:
                n=sum(r['value'] is not None for r in e['rows']);total=len(e['rows'])
                rows=[base|source_fields(e['source'])|{'series_id':r['id'],'scope':r['label'],'metric':e['metric'],'group':e['group'],'unit':e['unit'],'adjustment':e['adjustment'],'value':r['value'],'source_status':r['status'],'source_raw':r['raw'],'source_locator':r['source_locator'],'caveat':r['caveat'],'verification':'verified','coverage':coverage(n,total),'selected_count':total,'numeric_count':n,'warning_en':e['warning_en'],'warning_zh':e['warning_zh']} for r in e['rows']]
            items.append(rows)
        board_groups.append((board,items))
    for rule in rules['rules']:
        e=evaluate(workspace.db,rule);rows=[]
        base={'record_id':rule['id'],'record_kind':'watch','series_id':rule['ref']['series'][0],'saved_at':rule['created_at'],'watch_state':e['state'],'watch_operator':rule['operator'],'watch_threshold':rule['threshold'],'watch_baseline_sha256':rule['baseline_digest']}
        for endpoint in ('baseline','latest'):
            point=e[endpoint]
            if point is None:
                ref=rule['ref'] if endpoint=='baseline' else {}
                rows.append(base|{'endpoint':endpoint,'quarter':ref.get('period'),'release_id':ref.get('release'),'evidence_sha256':rule['baseline_digest'] if endpoint=='baseline' else None,'verification':'unverified','coverage':'unavailable','selected_count':1,'numeric_count':0,'source_status':'Endpoint unavailable','warning_en':'No endpoint value asserted.','warning_zh':'不提供未核验端点数值。'})
                continue
            s=sources.get(point['release'])
            if s is None:raise LookupError('watch source missing')
            n=int(point['value'] is not None)
            t=trend(workspace.db,point['release'],rule['ref']['series'][0]);meta=t['series']
            o=next((o for o in t['observations'] if o['period']==point['period']),None)
            if o is None:raise LookupError('watch observation missing')
            rows.append(base|source_fields(s)|{'endpoint':endpoint,'quarter':point['period'],'scope':point['label'],'metric':point['metric'],'group':meta['grp'],'unit':point['unit'],'adjustment':point['adjustment'],'value':point['value'],'source_status':point['status'],'source_raw':o['raw'],'source_locator':meta['dimensions'].get('source_locator'),'caveat':meta['caveat'],'evidence_sha256':point['evidence_sha256'],'verification':'verified','coverage':coverage(n,1),'selected_count':1,'numeric_count':n,'warning_en':point['warning_en'],'warning_zh':point['warning_zh']})
        watch_groups.append(rows)
    return board_groups,watch_groups

FIELDS=['record_kind','workspace','board_id','record_id','endpoint','series_id','scope','metric','group','quarter','value','unit','adjustment','source_status','source_raw','source_locator','verification','coverage','selected_count','numeric_count','publisher','release_id','release_title','published','source_url','source_sha256','licence','attribution','caveat','warning_en','warning_zh','evidence_sha256','saved_at','watch_state','watch_operator','watch_threshold','watch_baseline_sha256','workspace_revision','watch_revision','display_sha256']

def combined_csv(status,groups):
    board_groups,watch_groups=groups
    out=io.StringIO(newline='');writer=csv.writer(out);writer.writerow(FIELDS)
    rows=[r for _,items in board_groups for item in items for r in item]+[r for item in watch_groups for r in item]
    for r in rows:
        row=r|{'workspace_revision':status['workspace_revision'],'watch_revision':status['watch_revision'],'display_sha256':status['display_digest']}
        writer.writerow(safe_cell(row.get(k)) for k in FIELDS)
    return out.getvalue().encode('utf-8-sig')

def combined_html(status,groups):
    h=lambda v:html.escape(str(v),quote=True)
    boards,watches=groups;items=[item for _,group in boards for item in group]
    workspace_rows=[r for item in items for r in item]
    verified=sum(item[0]['verification']=='verified' for item in items)
    numeric=sum(r.get('value') is not None for r in workspace_rows)
    missing=sum(r['verification']=='verified' and r.get('value') is None for r in workspace_rows)
    unresolved=len(workspace_rows)-numeric-missing
    crossed=sum(item[0]['watch_state']=='crossed' for item in watches)
    sources={r['release_id']:r for r in workspace_rows+[r for item in watches for r in item] if r.get('source_sha256')}
    out=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>SkillsPulse NZ decision brief</title><style>body{font:15px/1.55 system-ui,sans-serif;color:#203930;max-width:900px;margin:24px auto;padding:22px}header{border-top:7px solid #17634d;padding-top:16px}h1{font-size:32px;line-height:1.12;margin:8px 0}h2,h3{color:#0b523c}h2{border-bottom:2px solid #bfd8cb;padding-bottom:5px;margin-top:26px}h3{margin-bottom:6px}p{margin:5px 0 10px}.summary{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:18px 0}.stat{background:#edf6f1;padding:12px;border:1px solid #c9ddd0;border-radius:6px}.stat strong{display:block;font-size:24px;color:#104f3e}.context{background:#f3f6f4;padding:12px;border-left:4px solid #608f78}.meta{font-size:12px;overflow-wrap:anywhere;color:#314d40}.missing{font-weight:bold;color:#8b2e15}article{padding-bottom:14px;border-bottom:1px solid #d9e4dc;overflow-wrap:anywhere}table{width:100%;border-collapse:collapse;text-align:left;margin:9px 0}th,td{padding:7px;border-bottom:1px solid #dce6df;overflow-wrap:anywhere}th{background:#edf3ef}caption{text-align:left;font-weight:bold;padding-bottom:6px}h2,h3,caption{break-after:avoid}tr{break-inside:avoid}.hash{font-family:monospace;overflow-wrap:anywhere}@media(max-width:550px){body{margin:0;padding:12px}.summary{grid-template-columns:1fr}table{font-size:12px}h1{font-size:26px}}@page{size:A4;margin:12mm}@media print{body{margin:0;padding:0;font-size:9.5pt;line-height:1.35}.summary{grid-template-columns:repeat(3,1fr);margin:9px 0}.stat{break-inside:avoid;padding:8px}.stat strong{font-size:18pt}h1{font-size:22pt}h2{margin-top:13px}h3{margin:6px 0}p{margin:3px 0 5px}article{padding-bottom:7px;break-inside:auto}th,td{padding:5px}thead{display:table-header-group}.meta{font-size:8pt}.context{padding:8px}}</style></head><body><header><p>SKILLSPULSE NZ · REVIEWED LOCAL EVIDENCE</p><h1>Combined decision brief <span lang="zh-CN">综合决策报告</span></h1><p>Official-source evidence saved for review, not a recommendation or a forecast.</p></header><main>',
      f'<div class="summary"><div class="stat"><strong>{len(boards)}</strong>Named workspaces</div><div class="stat"><strong>{verified}/{len(items)}</strong>Saved references reverified</div><div class="stat"><strong>{crossed}/{len(watches)}</strong>Watches crossed since baseline</div></div>',
      f'<p class="context">Workspace selected cells: <strong>{numeric}</strong> numeric, <strong>{missing}</strong> verified missing/suppressed, <strong>{unresolved}</strong> unverified. These are saved selections, not unique people, jobs, or national coverage. No live feed, forecast, or background notification. Missing is not zero. Historical releases remain pinned.</p>',
      f'<p class="meta">Workspace revision {status["workspace_revision"]} · Watch revision {status["watch_revision"]} · Display SHA-256: <span class="hash">{h(status["display_digest"])}</span></p>']
    def row_table(rows,watch=False):
        out.append('<table><caption>'+('Watch endpoint evidence' if watch else 'Selected published evidence')+'</caption><thead><tr><th scope="col">'+('Endpoint / scope' if watch else 'Scope')+'</th><th scope="col">Quarter</th><th scope="col">Value · original unit</th><th scope="col">Source status</th></tr></thead><tbody>')
        for r in rows:
            display=(str(r.get('value'))+' '+str(r.get('unit',''))) if r.get('value') is not None else 'Unavailable'
            scope=(r.get('endpoint','')+': ' if watch else '')+(r.get('scope') or r['series_id'])
            cell_class=' class="missing"' if r.get("value") is None else ""
            out.append(f'<tr><td>{h(scope)}</td><td>{h(r.get("quarter") or "—")}</td><td{cell_class}>{h(display)}</td><td>{h(r.get("source_status") or "—")}</td></tr>')
        out.append('</tbody></table>')
    def provenance(r):
        if not r.get('source_sha256'):
            out.append(f'<p class="missing">Original release {h(r.get("release_id") or "unknown")} not reverified; no asserted value.</p>')
        else:
            out.append(f'<p class="meta">Publisher: {h(r["publisher"])} · {h(r["release_title"])} · Published {h(r["published"])} · Release ID: {h(r["release_id"])}</p>')
        out.append(f'<p class="meta">Evidence SHA-256: <span class="hash">{h(r.get("evidence_sha256") or "Unavailable")}</span></p>')
    for b,board_items in boards:
        out.append(f'<section><h2>Workspace: {h(b["name"])}</h2><p>{len(board_items)} saved evidence items</p>')
        for i,rows in enumerate(board_items,1):
            r=rows[0];title=r.get('metric') or 'Unverified saved reference'
            out.append(f'<article><h3>{i}. {h(title)}</h3><p>{h(r["record_kind"])} · {h(r.get("group",""))} · {h(r.get("adjustment",""))} · {h(r.get("unit",""))}</p><p><strong>{r["numeric_count"]}/{r["selected_count"]} numeric selected cells</strong> · {h(r["coverage"])}</p>')
            row_table(rows);provenance(r)
            for row in rows:
                out.append(f'<p class="meta">Series: {h(row["series_id"])} · {h(row.get("caveat",""))} {h(row.get("source_locator") or "")}</p>')
            out.append(f'<p>{h(r["warning_en"])}</p><p lang="zh-CN">{h(r["warning_zh"])}</p></article>')
        out.append('</section>')
    out.append('<section><h2>Threshold watches · 阈值关注</h2>')
    if not watches:out.append('<p>No saved watches.</p>')
    labels={'crossed':'Threshold crossed since baseline','already_met':'Condition already met at baseline','no_newer':'No newer reviewed quarter','not_met':'Condition not met at latest reviewed point','latest_missing':'Latest observation missing','baseline_missing':'Baseline observation missing','incompatible':'Measurement incompatible','source_unavailable':'Source unavailable','unverified':'Baseline unverified'}
    for rows in watches:
        r=rows[0];metric=r.get('metric') or 'Unverified threshold baseline';unit=r.get('unit') or 'original source units not reverified'
        op='at or above' if r['watch_operator']=='at_or_above' else 'at or below'
        out.append(f'<article><h3>{h(metric)} · {h(r.get("scope") or r["series_id"])}</h3><p>Condition: {h(op)} {h(r["watch_threshold"])} {h(unit)} · <strong>{h(labels.get(r["watch_state"],r["watch_state"]))}</strong> ({h(r["watch_state"])})</p><p class="meta">Baseline reference SHA-256: {h(r["watch_baseline_sha256"])}</p>')
        row_table(rows,True)
        for endpoint in rows:
            out.append(f'<p><strong>{h(endpoint["endpoint"])}</strong></p>');provenance(endpoint)
            out.append(f'<p>{h(endpoint["warning_en"])}</p><p lang="zh-CN">{h(endpoint["warning_zh"])}</p>')
        out.append('</article>')
    out.append('</section><section><h2>Source register · 来源与许可</h2>')
    if not sources:out.append('<p>No reverified source records in this brief.</p>')
    for r in sources.values():
        out.append(f'<article><h3>{h(r["publisher"])} · {h(r["release_title"])}</h3><p>Published {h(r["published"])} · {h(r["release_id"])}</p><p class="meta">Source: {h(r["source_url"])}</p><p class="meta">Source SHA-256: {h(r["source_sha256"])}</p><p>Licence: {h(r["licence"])}</p><p>{h(r["attribution"])}</p></article>')
    out.append('</section></main><footer><p>Threshold crossing compares baseline and latest reviewed observations only; it does not show intervening periods or statistical significance. Independent analysis, no publisher endorsement.</p><p>Browser Print → Save as PDF. All content is local; no external fonts, scripts or requests.</p></footer></body></html>')
    return ''.join(out).encode('utf-8')

TREND_FIELDS=['series_id','scope','metric','group','quarter','value','unit','adjustment','source_status','source_raw','source_locator','publisher','release_id','release_title','published','source_url','source_sha256','licence','attribution','caveat','window_start','window_end','record_count','numeric_count','window_sha256','verification','warning']

def _trend_window(db,release,series,start,end):
    if not all(isinstance(v,str) and re.fullmatch(r'[A-Za-z0-9._-]{1,100}',v) for v in (release,series)) or not all(isinstance(q,str) and re.fullmatch(r'\d{4}-Q[1-4]',q) for q in (start,end)) or start>end:raise ValueError('invalid trend window')
    t=trend(db,release,series);s=t['series'];periods={o['period'] for o in t['observations']}
    if start not in periods or end not in periods:raise ValueError('window endpoints must be published observation records')
    r=next((x for x in list_releases(db) if x['id']==release),None)
    if r is None:raise LookupError('release unavailable')
    observations=[o for o in t['observations'] if start<=o['period']<=end]
    n=sum(o['value'] is not None for o in observations)
    receipt=sha({'release_id':release,'source_sha256':r['sha256'],'series':s,'start':start,'end':end,'observations':observations})
    warning='Inclusive reviewed observation records only; no interpolation, missing is not zero; not a forecast or a live measure.'
    if s['metric']=='Advertisement volume index':warning+=' Relative index: not absolute vacancy/job counts or demand rankings.'
    if s['metric']=='Total earnings':warning+=' Reported quarterly totals are not annual or individual earnings.'
    if s['adjustment']=='Actual':warning+=' Actual/non-seasonally adjusted values may reflect seasonal patterns.'
    shared={'series_id':s['id'],'scope':s['dimensions'].get(s['grp'],s['label']),'metric':s['metric'],'group':s['grp'],'unit':s['unit'],'adjustment':s['adjustment'],'source_locator':s['dimensions'].get('source_locator'),'caveat':s['caveat'],'window_start':start,'window_end':end,'record_count':len(observations),'numeric_count':n,'window_sha256':receipt,'verification':'recomputed_reviewed_snapshot','warning':warning}|source_fields(r)
    return shared,observations

def trend_window_csv(db,release,series,start,end):
    shared,observations=_trend_window(db,release,series,start,end)
    out=io.StringIO(newline='');writer=csv.writer(out);writer.writerow(TREND_FIELDS)
    for o in observations:
        row=shared|{'quarter':o['period'],'value':o['value'],'source_status':o['status'],'source_raw':o['raw']}
        writer.writerow(safe_cell(row.get(k)) for k in TREND_FIELDS)
    return out.getvalue().encode('utf-8-sig')

def trend_window_html(db,release,series,start,end):
    """Offline report from the exact same reviewed record window and receipt as CSV."""
    data,observations=_trend_window(db,release,series,start,end)
    h=lambda v:html.escape(str(v),quote=True)
    present=data['record_count'];numeric=data['numeric_count'];missing=present-numeric
    def ordinal(q):return int(q[:4])*4+int(q[-1])-1
    quarters=ordinal(end)-ordinal(start)+1;absent=quarters-present
    if present==1:context='One published source record in this window; this is not a time trend.'
    elif numeric<2:context='Fewer than two numeric observations; a trend cannot be established.'
    else:context='Selected source observations are reported individually. They do not establish a forecast, causal explanation or statistical significance.'
    if data['publisher']=='Stats NZ' and data['release_id'].startswith('stats-bed-'):
        status_note='Source codes: F = final, R = revised, C = confidential. Other source codes are shown verbatim.'
    else:status_note='Publisher source statuses are shown verbatim; blank numeric cells remain unavailable.'
    parts=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'"><title>SkillsPulse NZ selected period evidence</title><style>body{font:15px/1.55 system-ui,sans-serif;color:#203930;background:#fff;max-width:950px;margin:25px auto;padding:20px}header{border-top:7px solid #17634d;padding-top:14px}h1{font-size:29px;line-height:1.18;margin:6px 0}h2{font-size:21px;color:#0b523c;border-bottom:2px solid #bfd8cb;padding-bottom:5px;margin-top:25px}h2,caption{break-after:avoid}.lede{font-size:17px}.meta{font-size:13px;overflow-wrap:anywhere}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:16px 0}.stat{background:#edf6f1;border:1px solid #c9ddd0;border-radius:6px;padding:12px;overflow-wrap:anywhere}.stat strong{display:block;font-size:25px;color:#104f3e}.context{background:#f3f6f4;border-left:4px solid #608f78;padding:12px}p{margin:5px 0 10px}dl{display:grid;grid-template-columns:minmax(90px,1fr) 3fr;margin:10px 0}dt,dd{margin:0;padding:6px;border-bottom:1px solid #dce6df;overflow-wrap:anywhere}dt{font-weight:600}table{width:100%;border-collapse:collapse;text-align:left;table-layout:fixed}caption{text-align:left;font-weight:600;margin-bottom:8px}th,td{padding:8px;border-bottom:1px solid #dce6df;overflow-wrap:anywhere}th{background:#edf3ef}th:first-child{width:20%}th:nth-child(2){width:27%}.unavailable{font-weight:600;color:#8b2e15}.hash{font-family:monospace;overflow-wrap:anywhere}footer{border-top:1px solid #bfd8cb;margin-top:18px;padding-top:8px}.source{overflow-wrap:anywhere}@media(max-width:550px){body{margin:0;padding:12px;font-size:14px}.grid{grid-template-columns:1fr}.stat{padding:8px}.stat strong{font-size:21px}h1{font-size:24px}h2{font-size:18px}th,td{padding:5px;font-size:12px}dt,dd{padding:4px}}@page{size:A4;margin:12mm}@media print{body{margin:0;padding:0;font-size:10pt;line-height:1.35}.grid{grid-template-columns:repeat(3,1fr);margin:8px 0}.stat{padding:6px;break-inside:avoid}.stat strong{font-size:18pt}h1{font-size:23pt}h2{margin-top:12px;font-size:15pt}p{margin:3px 0 5px}dt,dd,th,td{padding:4px}.meta{font-size:8.5pt}thead{display:table-header-group}tr{break-inside:avoid}.context{padding:8px}}</style></head><body><header><p>SKILLSPULSE NZ · REVIEWED SOURCE EVIDENCE</p><h1>Selected period evidence <span lang="zh-CN">选定期间证据</span></h1><p class="lede">',f'{h(data["metric"])} · {h(data["scope"])}</p><p><strong>{h(start)} to {h(end)}</strong> · {h(data["unit"])} · {h(data["adjustment"])}</p></header><main>',
      f'<section aria-labelledby="coverage-title"><h2 id="coverage-title">Selected range · <span lang="zh-CN">选定范围</span></h2><div class="grid"><div class="stat"><strong>{numeric}</strong>Numeric observations</div><div class="stat"><strong>{missing}</strong>Published but missing / suppressed</div><div class="stat"><strong>{absent}</strong>Quarters without a published record</div></div>',
      f'<p>{present} actual source records across {quarters} calendar quarters (inclusive). No rows are invented for unpublished quarters.</p><p class="context">{h(context)} {h(data["warning"])}</p></section>',
      '<section aria-labelledby="definition-title"><h2 id="definition-title">Measurement and definition</h2><dl>']
    for title,key in (('Metric','metric'),('Scope','scope'),('Statistical group','group'),('Original unit','unit'),('Adjustment','adjustment'),('Series ID','series_id'),('Source locator','source_locator')):
        parts.append(f'<dt>{h(title)}</dt><dd>{h(data.get(key) or "Not supplied")}</dd>')
    parts.extend(['</dl>',f'<p><strong>Source definition / caveat:</strong> {h(data.get("caveat") or "No additional definition stored with this reviewed series; consult the original publication.")}</p></section>',
      '<section aria-labelledby="observed-title"><h2 id="observed-title">Actual published observations</h2><p>No interpolation. Missing is not zero. Values retain the original measurement unit.</p><table><caption>Selected published observation records, chronological order</caption><thead><tr><th scope="col">Quarter</th><th scope="col">Value</th><th scope="col">Source status</th><th scope="col">Raw source cell</th></tr></thead><tbody>'])
    for o in observations:
        value=o['value'];cell=' class="unavailable"' if value is None else ''
        shown='Unavailable' if value is None else str(value)
        parts.append(f'<tr><th scope="row">{h(o["period"])}</th><td{cell}>{h(shown)}</td><td>{h(o["status"] or "Not supplied")}</td><td>{h(o["raw"] if o["raw"] is not None else "Not supplied")}</td></tr>')
    parts.append(f'</tbody></table><p class="meta">{h(status_note)}</p></section><section aria-labelledby="source-title" class="source"><h2 id="source-title">Publication, provenance and licence</h2>')
    for title,key in (('Publisher','publisher'),('Publication','release_title'),('Published','published'),('Release ID','release_id'),('Official source URL','source_url'),('Source SHA-256','source_sha256'),('Licence','licence'),('Attribution','attribution'),('Window SHA-256','window_sha256'),('Verification','verification')):
        v=h(data[key])
        if key in {'source_url','licence'}:
            from urllib.parse import urlsplit
            try:
                u=urlsplit(str(data[key]));v=f'<a href="{v}" target="_blank" rel="noopener noreferrer">{v}</a>' if u.scheme=='https' and u.hostname and not u.username and not u.password else v
            except ValueError:pass
        parts.append(f'<p><strong>{h(title)}:</strong> <span class="{"hash" if key.endswith("sha256") else "meta"}">{v}</span></p>')
    parts.append('<p class="meta">The range receipt identifies the server-recomputed official observations, series metadata and source vintage; it is not a signature or a guarantee of present-day accuracy. No saved workspace data, questions or AI output are included. Independent statistical evidence, no publisher endorsement.</p></section></main><footer>Print using the browser Print command or Save as PDF. Standalone local report, no external resources. <span lang="zh-CN">未发布及缺失数据不作插值；本报告不是预测。</span></footer></body></html>')
    return ''.join(parts).encode('utf-8')
