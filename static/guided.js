// Phase12: bounded evidence-first guided analysis. No independent analytics engine.
(() => {
  'use strict';
  const $g = id => document.getElementById(id);
  const words = {
    en: {
      kicker:'OFFICIAL DATA', title:'Guided analysis', intro:'Start with a region or industry. Choose one published measurement, then review the exact evidence before opening the existing analysis tools.',
      group:'Choose an analysis type', region:'Regional analysis', industry:'Industry analysis', measure:'Published measurement and source', scope:'Region or industry', peer:'Compare with (optional)', noPeer:'No comparison — inspect one series',
      review:'Review published evidence', retry:'Retry loading catalogue', loading:'Loading reviewed local catalogues…', ready:'Choose a measurement and scope to review its evidence.', reviewed:'Exact published evidence reviewed. Open the trend or compatible comparison below.', unavailable:'Catalogue unavailable or incomplete. Retry before continuing.',
      working:'Reading exact published observations…', fail:'Evidence could not be verified. Retry; no selection was changed.', stale:'Selection changed. Review current evidence again.',
      source:'Official publication', published:'Published', coverage:'Catalogue span', latest:'Latest published quarter', status:'Source status', unit:'Measurement / unit', single:'Single-quarter report only; it is not a historical trend.',
      limits:'Historical statistical observations only. These are not forecasts, causal explanations, current vacancy counts or hiring recommendations. Never combine different measures or treat missing values as zero.',
      common:'Latest shared published quarter', noCommon:'No common published quarter; comparison unavailable.', numeric:'Numeric coverage', rows:'Published comparison', trend:'Open original series / trend', compare:'Open exact comparison',
      applying:'Opening the selected evidence…', applied:'Existing analysis controls loaded. Workspace evidence was not modified.', applyFail:'Could not load exact controls. Review again before using the analysis.',
      confirm:'Opening an analysis replaces the current unsaved Explore selection. Saved workspaces stay unchanged.', none:'No verified local measurement is available for this type.', compareNote:'Only a second scope with the same publication, measurement, group, unit, adjustment, geography basis and survey is offered.',
      definition:'Original publisher limitation', missing:'Not available',
    },
    zh: {
      kicker:'官方数据', title:'引导式分析', intro:'先选择地区或行业，再选择已有的官方统计口径。查看准确证据后，进入现有分析工具。',
      group:'选择分析类型', region:'地区分析', industry:'行业分析', measure:'已发布统计指标及来源', scope:'地区或行业', peer:'比较对象（可选）', noPeer:'不比较，仅查看一个指标',
      review:'核对已发布证据', retry:'重新加载目录', loading:'正在加载已核验本地目录…', ready:'请选择统计指标及范围后核对证据。', reviewed:'已核对准确的官方发布证据。可打开趋势或相同口径的比较。', unavailable:'统计目录暂不可用或不完整，请重试。',
      working:'正在读取准确的官方观测值…', fail:'暂未能核验证据。请重试，原筛选未更改。', stale:'选择已更改，请重新核对证据。',
      source:'官方发布来源', published:'发布日期', coverage:'目录覆盖期', latest:'最新已发布季度', status:'来源状态', unit:'统计口径 / 单位', single:'仅单季度报告，不构成历史趋势。',
      limits:'仅反映历史统计观测值，不代表预测、因果解释、实时职位空缺或招聘建议。不可混合不同口径，也不能将缺失值视为零。',
      common:'最新共同发布季度', noCommon:'无共同发布季度，无法比较。', numeric:'数值覆盖', rows:'已发布的比较结果', trend:'打开原始指标／趋势', compare:'打开准确的对比',
      applying:'正在打开已选证据…', applied:'已载入现有分析控件，已保存工作区未更改。', applyFail:'未能载入准确的筛选控件，请重新核对后使用。',
      confirm:'打开分析将替换当前未保存的探索筛选；已保存的工作区不会更改。', none:'这一类型没有可核验的本地统计指标。', compareNote:'仅提供同一发布版本、指标、统计分类、单位、调整方式、地区基础和调查的一致口径作为比较对象。',
      definition:'原发布方指标限制（英文原文）', missing:'不可用',
    }
  };
  const t = k => words[lang === 'zh' ? 'zh' : 'en'][k] || k;
  const ids = ['guided-type','guided-measure','guided-scope','guided-peer'];
  let sets=[], snapshot=null, seq=0, busy=false, available=false;
  function message(key) {$g('guided-status').dataset.key=key;$g('guided-status').textContent=t(key);}
  function setOptions(id, list, current, display, blank) {
    const el=$g(id);el.replaceChildren();
    if(blank) el.add(new Option(t(blank),''));
    for(const item of list)el.add(new Option(display(item),item.id));
    if(list.some(x=>x.id===current)||blank&&current==='')el.value=current;
    el.disabled=busy||!list.length;
  }
  function group() {return sets.find(x=>x.id===$g('guided-measure').value)}
  function candidate() {return group()?.entries.find(x=>x.id===$g('guided-scope').value)}
  function peer() {return group()?.entries.find(x=>x.id===$g('guided-peer').value)}
  function clearEvidence(key='ready') {seq++;snapshot=null;$g('guided-result').hidden=true;message(key);enabled();}
  function enabled() {
    for(const id of ids)$g(id).disabled=busy||!available||($g(id).options.length===0);
    for(const o of $g('guided-type').options)o.disabled=available&&!sets.some(s=>s.type===o.value);
    $g('guided-review').disabled=busy||!candidate()||!available;
    $g('guided-open-trend').disabled=busy||!snapshot;
    $g('guided-open-compare').disabled=busy||!snapshot?.comparison?.period||!snapshot.comparison.coverage?.numeric_count;
  }
  function measureLabel(x) {
    const e=x.entries[0], geo=e.dimensions?.geography_basis, survey=e.dimensions?.survey;
    return [label(e.metric,metricLabels),label(e.adjustment,adjustmentLabels),e.unit,geo&&geo!=='not applicable'?geo:'',survey||'',x.release.title].filter(Boolean).join(' · ');
  }
  function repaintOptions() {
    const typeEl=$g('guided-type');if(sets.length&&!sets.some(s=>s.type===typeEl.value))typeEl.value=sets[0].type;
    const type=typeEl.value, filtered=sets.filter(s=>s.type===type);
    setOptions('guided-measure',filtered,$g('guided-measure').value,measureLabel);
    const target=candidate()?.id||$g('guided-scope').value||'';
    const es=group()?.entries||[];
    setOptions('guided-scope',es,target,e=>discoveryScopeLabel(e));
    const chosen=$g('guided-scope').value;
    setOptions('guided-peer',es.filter(e=>e.id!==chosen),$g('guided-peer').value,e=>discoveryScopeLabel(e),'noPeer');
    enabled();
  }
  function translate() {
    $g('guided-panel').querySelectorAll('[data-guide-word]').forEach(x=>x.textContent=t(x.dataset.guideWord));
    for(const o of $g('guided-type').options)o.textContent=t(o.value==='Region'?'region':'industry');
    const key=$g('guided-status').dataset.key;if(key)message(key);
    repaintOptions();if(snapshot)render(snapshot);
  }
  async function initialize() {
    busy=true;available=false;clearEvidence('loading');$g('guided-retry').hidden=true;
    try {
      const catalogueReleases=(await get('/api/releases')).filter(r=>r.active);
      if(!catalogueReleases.length)throw Error('empty catalogue');
      const results=await Promise.all(catalogueReleases.map(async r=>({release:r,entries:await discoverCatalog(r.id)})));
      const mapped=new Map();
      for(const r of results)for(const e of r.entries){
        if(!['Region','Industry'].includes(e.grp)||!e.points||!e.first||!e.last)continue;
        const key=JSON.stringify([r.release.id,compareCompatibility(e)]);
        if(!mapped.has(key))mapped.set(key,{id:key,release:r.release,type:e.grp,entries:[]});
        mapped.get(key).entries.push(e);
      }
      // Favor current Stats NZ data; no implied equivalence with MBIE job ad groups.
      const rank=x=>x.release.dataset==='stats-bed'&&x.entries[0].metric==='Filled jobs'&&x.entries[0].adjustment==='Actual'?0:x.release.dataset==='stats-lms'?1:x.release.dataset==='stats-bed'?2:3;
      sets=[...mapped.values()].filter(x=>x.entries.length).sort((a,b)=>rank(a)-rank(b)||measureLabel(a).localeCompare(measureLabel(b)));
      for(const x of sets){x.compareOrder=x.entries.map(e=>e.id);x.entries.sort((a,b)=>discoveryPrincipal(a).localeCompare(discoveryPrincipal(b)));}
      available=sets.length>0;message(available?'ready':'none');
    }catch{sets=[];message('unavailable');$g('guided-retry').hidden=false;}
    finally{busy=false;repaintOptions();}
  }
  function line(host,k,value) {
    const p=document.createElement('p'),strong=document.createElement('strong');
    strong.textContent=t(k)+': ';p.append(strong,document.createTextNode(String(value??t('missing'))));host.append(p);
  }
  function render(s) {
    const host=$g('guided-evidence');host.replaceChildren();
    const release=s.group.release, e=s.entry, last=s.trend.observations.at(-1);
    line(host,'unit',[discoveryScopeLabel(e),label(e.metric,metricLabels),label(e.adjustment,adjustmentLabels),e.unit,e.dimensions?.geography_basis,e.dimensions?.survey].filter(Boolean).join(' · '));
    line(host,'latest',last?last.period+' · '+(last.value===null?t('missing'):fmt(last.value,lang))+' '+e.unit:'—');
    line(host,'status',last?.status||'—');
    line(host,'coverage',e.first+' – '+e.last);
    line(host,'source',release.title+' · '+t('published')+' '+release.published);
    const source=document.createElement('p');safeLink(source,T('official'),release.source_url);host.append(source);
    line(host,'definition',e.caveat||'—');
    if(e.points<2)line(host,'coverage',t('single'));
    if(s.comparison) {
      const c=s.comparison;
      if(!c.period){line(host,'rows',t('noCommon'));}
      else {
        line(host,'common',c.period+' · '+c.unit);
        line(host,'numeric',c.coverage.numeric_count+'/'+c.coverage.selected_count);
        for(const r of c.rows)line(host,'rows',r.label+' · '+(r.value===null?t('missing'):fmt(r.value,lang))+' '+c.unit+' · '+t('status')+' '+r.status);
        const note=document.createElement('p');note.textContent=lang==='zh'?c.warning_zh:c.warning_en;host.append(note);
      }
    }
    $g('guided-result').hidden=false;enabled();
  }
  async function review() {
    const g=group(),e=candidate(),p=peer();
    if(!available||!g||!e||busy)return;
    const id=++seq;snapshot=null;busy=true;enabled();$g('guided-result').hidden=true;message('working');
    try {
      const request={release:g.release.id,series:e.id};
      const trend=await get('/api/trend?'+new URLSearchParams(request));
      if(trend.series.id!==e.id||trend.series.release_id!==g.release.id||!Array.isArray(trend.observations)||!trend.observations.length)throw Error('unexpected trend');
      let comparison=null;
      if(p)comparison=await get('/api/compare?'+new URLSearchParams({release:g.release.id,series:g.compareOrder.filter(id=>id===e.id||id===p.id).join(',')}));
      if(id!==seq)return;
      if(comparison&&(comparison.release.id!==g.release.id||comparison.unit!==e.unit||comparison.metric!==e.metric||comparison.adjustment!==e.adjustment||comparison.rows.length!==2||![e.id,p.id].every(id=>comparison.rows.some(row=>row.id===id))))throw Error('unexpected comparison');
      snapshot={group:g,entry:e,peer:p,trend,comparison};message('reviewed');render(snapshot);
    }catch{if(id===seq)message('fail');}
    finally{if(id===seq){busy=false;enabled();}}
  }
  async function openAnalysis(compareMode) {
    const s=snapshot;if(!s||busy||compareMode&&(!s.comparison?.period||!s.peer))return;
    busy=true;enabled();message('applying');
    try {
      const release=$g('release'),value=s.group.release.id;
      if(![...release.options].some(x=>x.value===value))throw Error('catalogue changed');
      release.value=value;
      const scopeFilter=$g('scope-filter');if(scopeFilter)scopeFilter.value='';
      const verified=await loadRelease(false,s.entry.id,'');
      const observed=current?.observations, reviewed=s.trend.observations;
      if(!verified||release.value!==value||$g('series').value!==s.entry.id||current?.series?.id!==s.entry.id||current.series.release_id!==value||!Array.isArray(observed)||observed.length!==reviewed.length||observed.some((x,i)=>['period','value','status','raw'].some(k=>x[k]!==reviewed[i][k])))throw Error('selection unavailable or changed');
      if(compareMode){
        rebuildCompare(compareCompatibility(s.entry));
        const chosen=[s.entry.id,s.peer.id],list=[...$g('compare-options').querySelectorAll('input')];
        if(!chosen.every(id=>list.some(x=>x.value===id)))throw Error('comparison unavailable');
        $g('compare-search').value='';
        for(const box of list)box.checked=chosen.includes(box.value);
        invalidateComparison();$g('compare-period').value=s.comparison.period;updateCompareSelection();
        await runCompare();
        if(!compareCurrent||compareCurrent.period!==s.comparison.period||compareCurrent.evidence_digest!==s.comparison.evidence_digest){invalidateComparison();throw Error('comparison failed or changed');}
      }
      message('applied');
      if(document.documentElement.dataset.activeView==='guided'||document.documentElement.dataset.activeView==='all')window.navigateSkillsPulse(compareMode?'#compare-title':'#chart-title',$g(compareMode?'compare-title':'chart-title'));
    }catch{if($g('release').value===s.group.release.id&&(!$g('series').value||$g('series').value===s.entry.id)){clearTrend(T('failure'));$('trend-retry').hidden=false;invalidateComparison();}clearEvidence('applyFail');if(document.documentElement.dataset.activeView==='guided'){const messageEl=$g('guided-status');messageEl.tabIndex=-1;messageEl.focus({preventScroll:true});}}
    finally{busy=false;enabled();}
  }
  for(const id of ids)$g(id).addEventListener('change',()=>{clearEvidence('stale');repaintOptions();});
  $g('guided-review').addEventListener('click',review);
  $g('guided-retry').addEventListener('click',initialize);
  $g('guided-open-trend').addEventListener('click',()=>openAnalysis(false));
  $g('guided-open-compare').addEventListener('click',()=>openAnalysis(true));
  $g('lang').addEventListener('click',translate);
  translate();
  // No catalogue fan-out until the user chooses the guided route.
  let started=false;function start(){if(!started){started=true;initialize();}}
  function startOnRoute(){if(document.documentElement.dataset.activeView==='guided'||['#guided-title','#guided'].includes(location.hash))start();}
  // pushState navigation does not emit hashchange. Listen for the actual rendered route.
  window.addEventListener('skillspulse:viewchange',startOnRoute);window.addEventListener('hashchange',startOnRoute);startOnRoute();
  // The explicitly requested continuous view also exposes the guide; initialize only when reached.
  if('IntersectionObserver' in window){const observer=new IntersectionObserver(items=>{if(items.some(x=>x.isIntersecting)&&document.documentElement.dataset.activeView==='all'){start();observer.disconnect()}});observer.observe($g('guided-panel'));}
})();
