// Phase13 historical Census occupation profile. Separate from quarterly indicators.
(() => {
  'use strict';
  const el = id=>document.getElementById(id);
  const strings={
    en:{kicker:'2023 CENSUS · HISTORICAL PROFILE',title:'Occupation profile',intro:'How many employed usual residents aged 15+ were in an occupation in your selected region on Census night? Search original ANZSCO labels, exact four-digit codes or selected English/Chinese search hints. Hints only navigate to the published occupation group; they are not exact job-title classifications.',
      occupation:'Occupation (ANZSCO level 4)',search:'Find by occupation or four-digit code',searchHint:'Examples: software, registered nurses, 2613, 软件开发',choose:'Choose a published occupation',region:'Region of usual residence',peer:'Optional comparison region',noPeer:'No comparison',review:'Review Census evidence',retry:'Retry catalogue',loading:'Loading the reviewed Census catalogue…',ready:'Choose an occupation and region. Nothing changes in the quarterly analysis.',reviewed:'Exact Census evidence reviewed. The quarterly analysis remains unchanged.',few:'No occupations match. Try a broader original English label or exact four-digit code.',clearSearch:'Clear search and browse all groups',match:'Matching published occupation choices',busy:'Reading the exact historical profile…',failed:'Could not verify the evidence. Retry the profile; no stale result is shown.',catalogueFailed:'Census catalogue unavailable. Retry before continuing.',stale:'Selection changed. Review the current profile.',
      counts:'Published count of employed usual residents aged 15+',date:'Reference date (Census night)',source:'Source',unknownPublished:'Publication date not supplied in this extract.',status:'Source status',published:'Published',confidential:'Confidential / suppressed',notAvailable:'Unavailable (not zero)',sourceHash:'Source SHA-256',licence:'CC BY 4.0 licence',sourceLink:'Original table ↗',rawLink:'Source CSV ↗',coverage:'Catalogue coverage',regions:'geographies (including New Zealand)',numeric:'Published numeric counts',missing:'Confidential counts',selected:'Selected region',comparison:'Same occupation, same Census date',compareCoverage:'Comparison coverage',count:'Employed people',warning:'This is a point-in-time historical count of employed usual residents, not current vacancies, hiring demand, personal pay, a quarterly trend or a count of workplace jobs. Do not add overlapping geographic regions or infer suppressed cells.',quality:'Moderate source data quality; 16.3% of occupation responses were imputed. Counts are randomly rounded for confidentiality. Sex-at-birth Total is directly published, not calculated here.',exportProfile:'Export profile CSV ↓',exportCompare:'Export comparison CSV ↓',downloading:'Checking reviewed evidence before export…',downloaded:'Verified CSV downloaded.',exportStale:'Evidence changed; review again before downloading.',exportFailed:'Export could not be verified. Please retry.'},
    zh:{kicker:'2023 年人口普查 · 历史概况',title:'职业就业概况',intro:'在人口普查当晚，指定地区中有多少名 15 岁及以上就业常住居民从事某一职业？可搜索原英文 ANZSCO 职业名称、准确四位编码或部分中英文搜索词。搜索词仅用于导航至原官方职业组，不代表具体职位分类。',
      occupation:'职业（ANZSCO 第 4 级）',search:'按职业名称或四位编码搜索',searchHint:'例如：软件开发、注册护士、2613、software',choose:'请选择已发布职业',region:'通常居住地区',peer:'可选对比地区',noPeer:'不比较',review:'核对人口普查证据',retry:'重新加载目录',loading:'正在加载已核验人口普查目录…',ready:'请选择职业及地区；现有季度分析不受影响。',reviewed:'已核对准确人口普查证据；现有季度分析保持不变。',few:'未匹配到职业，请尝试更宽泛的原英文名称或准确四位编码。',clearSearch:'清除搜索并浏览全部职业组',match:'项匹配的已发布职业',busy:'正在读取准确的历史统计…',failed:'未能核验证据，请重试；不会显示旧结果。',catalogueFailed:'人口普查目录暂不可用，请重试。',stale:'选择已变更，请重新核对。',
      counts:'已发布的 15 岁及以上就业常住居民人数',date:'参考日期（人口普查当晚）',source:'来源',unknownPublished:'此摘录未提供正式发布日期。',status:'来源状态',published:'已发布',confidential:'保密／抑制',notAvailable:'不可用（不是零）',sourceHash:'来源 SHA-256',licence:'CC BY 4.0 许可证',sourceLink:'原始数据表 ↗',rawLink:'来源 CSV ↗',coverage:'目录覆盖',regions:'个地理口径（含新西兰全国）',numeric:'已发布数值',missing:'保密数值',selected:'所选地区',comparison:'同一职业、同一人口普查日期',compareCoverage:'比较覆盖',count:'就业人数',warning:'这是某一历史时点的就业常住居民人数，不是当前招聘空缺、用工需求、个人工资、季度趋势或工作地点岗位数。不可相加重叠地区或推算保密数据。',quality:'来源数据质量评级为中等；16.3% 职业回答经插补。人数经随机舍入保护保密性。出生性别合计是直接发布数值，并非本软件计算。',exportProfile:'导出职业概况 CSV ↓',exportCompare:'导出对比 CSV ↓',downloading:'正在核验已审核证据后导出…',downloaded:'已下载核验 CSV。',exportStale:'证据已变化，请重新核对后下载。',exportFailed:'未能核验导出，请重试。'}
  };
  const presetWords={en:{kicker:'TRY A REAL ANALYST TASK',title:'Software programmers: Waikato and Auckland',description:'Open the exact historical ANZSCO 2613 Census comparison (7 March 2023), then optionally review separate workforce context. Not current hiring demand or salaries.',notice:'Replaces the unsaved occupation selection only. Quarterly analysis and saved workspaces stay unchanged.',action:'Review this verified example →'},zh:{kicker:'试用真实分析任务',title:'软件程序员：怀卡托与奥克兰',description:'打开准确历史 ANZSCO 2613 人口普查对比（2023年3月7日），然后可独立审核劳动力背景。不代表当前招聘需求或薪资。',notice:'仅替换未保存职业选择，季度分析及已保存工作区不变。',action:'审核此已核验示例 →'}};
  Object.assign(strings.en,{presetLoading:'Preparing the exact published example…',presetUnavailable:'The exact example occupation or region is not available in this verified catalogue. No substitute has been selected.',presetReviewed:'Exact Census evidence reviewed for the Waikato / Auckland example. Broader workforce context is optional below.'});Object.assign(strings.zh,{presetLoading:'正在准备准确已发布示例…',presetUnavailable:'此已核验目录缺少准确示例职业或地区，未选择替代项。',presetReviewed:'已核对怀卡托／奥克兰准确人口普查示例。下方可选择审核劳动力背景。'});
  const t=k=>strings[lang==='zh'?'zh':'en'][k]||k;
  let catalog=null, result=null, seq=0, busy=false, started=false, downloadBusy=false;
  const example=Object.freeze({occupation:'2613',region:'Waikato Region',peer:'Auckland Region'});let pendingExample=false,openingExample=false;
  const local = ['occupation-search-clear','occupation-search','occupation-code','occupation-region','occupation-peer'];
  const val=id=>el(id).value;
  function status(id,key){el(id).dataset.message=key;el(id).textContent=key?t(key):'';}
  const region=code=>catalog?.regions.find(r=>r.code===code);
  const occupation=code=>catalog?.occupations.find(o=>o.code===code);
  function options(id,list,selected,blank=null){
    const select=el(id);select.replaceChildren();
    if(blank!==null)select.add(new Option(t(blank),''));
    for(const x of list)select.add(new Option(id==='occupation-code'?x.code+' · '+x.label:x.label,x.code));
    if(list.some(x=>x.code===selected)||blank!==null&&selected==='')select.value=selected;
  }
  const navigationAliases={
    '2611':['商务分析','业务分析','business analyst','ICT business analyst','systems analyst'], '2247':['管理分析','business analyst','organisation analyst'], '2632':['软件测试','IT测试','software tester','test engineer','ICT support engineer'], '3131':['技术支持','IT support technician'], '4114':['enrolled nurse','登记护士'], '2613':['软件','软件开发','程序员','应用程序','software developer','developer programmer'], '2621':['数据库','系统管理员','网络安全','信息安全'],
    '2544':['注册护士','护士','registered nurse'], '2543':['护士经理','护理管理'], '2542':['护理教育','护理研究'],
    '2531':['全科医生','住院医师','医生'], '2539':['医生','其他医疗医生'],
    '2211':['会计','会计师'], '2251':['市场营销','广告','数字营销','digital marketing'], '2713':['律师','法律'],
    '2725':['社会工作者','社工'], '4117':['福利支持','支持工作者'], '4231':['老年照护','残障照护'],
    '4233':['护理助理','个人照护'], '2332':['土木工程师','土木工程'], '1331':['建筑经理','施工经理'],
    '2321':['建筑师','景观建筑师'], '2411':['幼教','幼儿教师'], '2412':['小学教师'],
    '2414':['中学教师'], '3411':['电工'], '3513':['厨师'], '4211':['儿童照护']
  };
  function searchChoices(){
    const q=val('occupation-search').normalize('NFKC').toLowerCase().trim(), old=val('occupation-code');
    const matches=(catalog?.occupations||[]).filter(o=>!q||(/^\d+$/.test(q)?o.code===q:o.label.toLowerCase().includes(q)||q===o.code+' · '+o.label.toLowerCase()||(navigationAliases[o.code]||[]).some(x=>x.includes(q))));
    options('occupation-code',matches,old,'choose');
    el('occupation-match').textContent=matches.length?fmt(matches.length,lang)+' '+t('match'):t('few');
    el('occupation-search-clear').hidden=!q;
  }
  function updateRegions(){
    const current=val('occupation-region'), peer=val('occupation-peer'), rows=catalog?.regions||[];
    options('occupation-region',rows,current,null);
    options('occupation-peer',rows.filter(x=>x.code!==val('occupation-region')),peer,'noPeer');
  }
  function enable(){
    for(const id of local)el(id).disabled=busy||!catalog;
    el('occupation-review').disabled=busy||!occupation(val('occupation-code'))||!region(val('occupation-region'));
    el('occupation-export-profile').disabled=busy||downloadBusy||!result;
    el('occupation-export-compare').disabled=busy||downloadBusy||!result?.compare;
  }
  function invalidate(key='stale'){++seq;result=null;window.dispatchEvent(new CustomEvent('skillspulse:occupation-invalidated'));downloadBusy=false;el('occupation-result').hidden=true;status('occupation-status',key);status('occupation-export-status','');enable();}
  function sourceRender(source){
    const box=el('occupation-source');box.replaceChildren();
    const p=document.createElement('p');p.textContent=source.title+' · '+source.publisher+' · '+t('date')+': '+source.reference_date;box.append(p);
    const pub=document.createElement('p');pub.textContent=source.publication_date||t('unknownPublished');box.append(pub);
    const links=document.createElement('p');safeLink(links,t('sourceLink'),source.source_url);safeLink(links,t('rawLink'),source.download_url);safeLink(links,t('licence'),source.licence_url);box.append(links);
    const details=document.createElement('details'),summary=document.createElement('summary');summary.textContent=lang==='zh'?'完整来源、许可、校验和限制':'Full provenance, licence, checksums and limitations';details.append(summary);
    const attr=document.createElement('p');attr.textContent=source.attribution+' · '+t('sourceHash')+' '+source.sha256;details.append(attr);
    const logical=document.createElement('p');logical.textContent=(lang==='zh'?'逻辑快照 SHA-256':'Logical snapshot SHA-256')+' '+catalog.logical_sha256;details.append(logical);
    const caveat=document.createElement('p');caveat.textContent=lang==='zh'?source.caveat_zh:source.caveat_en;details.append(caveat);box.append(details);
  }
  function catalogRender(){
    const c=catalog.coverage;el('occupation-coverage').textContent=t('coverage')+': '+fmt(c.occupation_count,lang)+' '+t('match')+' · '+fmt(c.region_count,lang)+' '+t('regions')+' · '+t('numeric')+' '+fmt(c.numeric_count,lang)+' · '+t('missing')+' '+fmt(c.missing_count,lang);
    sourceRender(catalog.source);
  }
  function render(){
    if(!result)return;const p=result.profile;
    el('occupation-result').hidden=false;
    el('occupation-result-title').textContent=p.occupation.code+' · '+p.occupation.label+' · '+p.region.label;
    el('occupation-value').textContent=p.value===null?t('notAvailable'):fmt(p.value,lang);
    el('occupation-value-status').textContent=t('date')+': '+p.reference_date+' · '+t('status')+': '+t(p.status);
    el('occupation-comparison').hidden=!result.compare;
    if(result.compare){
      const c=result.compare;el('occupation-comparison-coverage').textContent=t('compareCoverage')+': '+c.coverage.numeric_count+'/'+c.coverage.selected_count+' · '+c.reference_date;
      const tbody=el('occupation-comparison-rows');tbody.replaceChildren();
      for(const r of c.rows){
        const tr=document.createElement('tr');
        for(const txt of [r.region.label,r.value===null?t('notAvailable'):fmt(r.value,lang),t(r.status)]){const td=document.createElement('td');td.textContent=txt;tr.append(td)}tbody.append(tr);
      }
      el('occupation-comparison-warning').textContent=lang==='zh'?c.warning_zh:c.warning_en;
    }
    sourceRender(p.source);enable();
  }
  async function initialize(){
    if(busy)return;busy=true;catalog=null;invalidate('loading');el('occupation-retry').hidden=true;
    try {
      const c=await get('/api/occupation/catalog');
      if(!Array.isArray(c.regions)||!Array.isArray(c.occupations)||!c.regions.length||!c.occupations.length||!c.source)throw Error('invalid catalogue');
      catalog=c;searchChoices();options('occupation-region',c.regions,'Total New Zealand');updateRegions();catalogRender();status('occupation-status','ready');
    }catch{status('occupation-status','catalogueFailed');el('occupation-retry').hidden=false;}
    finally{busy=false;enable();drainExample();}
  }
  function valid(p,r,o){
    return p?.region?.code===r&&p?.occupation?.code===o&&p.reference_date==='2023-03-07'&&p.source?.sha256===catalog?.source?.sha256&&
    /^[a-f0-9]{64}$/.test(p.evidence_digest||'')&&((p.status==='published'&&Number.isInteger(p.value)&&p.value>=0)||(p.status==='confidential'&&p.value===null));
  }
  async function review(){
    const o=val('occupation-code'),r=val('occupation-region'),p=val('occupation-peer');
    if(!occupation(o)||!region(r)||busy)return;
    invalidate('busy');const id=seq;busy=true;enable();
    try{
      const profile=await get('/api/occupation/profile?'+new URLSearchParams({region:r,occupation:o}));
      if(!valid(profile,r,o))throw Error('invalid profile');
      let compare=null;
      if(p){compare=await get('/api/occupation/compare?'+new URLSearchParams({mode:'occupation_across_regions',fixed:o,selected:[r,p].join(',')}));
        if(compare.mode!=='occupation_across_regions'||compare.fixed!==o||compare.reference_date!==profile.reference_date||compare.source?.sha256!==profile.source.sha256||!Array.isArray(compare.rows)||compare.rows.length!==2||![r,p].every(code=>compare.rows.some(row=>valid(row,code,o)))||!/^[a-f0-9]{64}$/.test(compare.evidence_digest||''))throw Error('invalid compare');}
      if(id!==seq)return;result={profile,compare,region:r,occupation:o,peer:p};status('occupation-status','reviewed');render();window.dispatchEvent(new CustomEvent('skillspulse:occupation-reviewed',{detail:result}));
    }catch{if(id===seq)status('occupation-status','failed');}
    finally{if(id===seq){busy=false;enable();drainExample();}}
  }
  async function download(compareMode){
    if(!result||busy||downloadBusy||compareMode&&!result.compare)return;
    const s=result,id=seq;
    const params=compareMode?{mode:'occupation_across_regions',fixed:s.occupation,selected:[s.region,s.peer].join(','),digest:s.compare.evidence_digest}:{region:s.region,occupation:s.occupation,digest:s.profile.evidence_digest};
    downloadBusy=true;enable();status('occupation-export-status','downloading');
    try{
      const route=compareMode?'compare-csv':'profile-csv',res=await fetch('/api/occupation/'+route+'?'+new URLSearchParams(params),{cache:'no-store'});
      if(id!==seq)return;
      if(res.status===409||res.status===503){result=null;window.dispatchEvent(new CustomEvent('skillspulse:occupation-invalidated'));el('occupation-result').hidden=true;status('occupation-status','exportStale');enable();return;}
      if(!res.ok||!res.headers.get('content-type')?.includes('text/csv'))throw Error('invalid export');
      const body=await res.blob();if(id!==seq)return;
      const link=document.createElement('a'),url=URL.createObjectURL(body);link.href=url;link.download='skillspulse-census-'+route+'.csv';document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);status('occupation-export-status','downloaded');
    }catch{if(id===seq)status('occupation-export-status','exportFailed');}
    finally{if(id===seq){downloadBusy=false;enable();drainExample();}}
  }
  function openExample(){
    pendingExample=true;
    // The only side effect is changing unsaved occupation selectors and reading exact official evidence.
    window.navigateSkillsPulse('#occupation-title',el('occupation-title'));
    if(!catalog&&!busy){started=true;initialize();}else drainExample();
  }
  async function drainExample(){
    if(!pendingExample||openingExample||busy||downloadBusy||!catalog)return;
    pendingExample=false;openingExample=true;
    try {
      invalidate('presetLoading');
      if(!occupation(example.occupation)||!region(example.region)||!region(example.peer)){status('occupation-status','presetUnavailable');return;}
      el('occupation-search').value=example.occupation;searchChoices();el('occupation-code').value=example.occupation;
      el('occupation-region').value=example.region;updateRegions();el('occupation-peer').value=example.peer;
      if(val('occupation-code')!==example.occupation||val('occupation-region')!==example.region||val('occupation-peer')!==example.peer){status('occupation-status','presetUnavailable');return;}
      enable();await review();
      if(result?.occupation===example.occupation&&result?.region===example.region&&result?.peer===example.peer){status('occupation-status','presetReviewed');if(['occupation','all'].includes(document.documentElement.dataset.activeView)){const title=el('occupation-result-title');title.tabIndex=-1;title.focus({preventScroll:true});title.scrollIntoView({block:'start',behavior:'instant'});}}
    }finally{openingExample=false;if(pendingExample)drainExample();}
  }
  function translate(){
    document.querySelectorAll('[data-preset-word]').forEach(x=>x.textContent=presetWords[lang==='zh'?'zh':'en'][x.dataset.presetWord]);
    el('occupation-panel').querySelectorAll('[data-occ-word]').forEach(x=>x.textContent=t(x.dataset.occWord));
    el('occupation-search').placeholder=t('searchHint');
    for(const id of ['occupation-status','occupation-export-status']){const key=el(id).dataset.message;if(key)status(id,key);}
    if(catalog){searchChoices();updateRegions();catalogRender();if(result)render();}
    enable();
  }
  el('occupation-search').addEventListener('input',()=>{pendingExample=false;invalidate();searchChoices();enable();});
  el('occupation-search-clear').addEventListener('click',()=>{pendingExample=false;el('occupation-search').value='';el('occupation-code').value='';invalidate();searchChoices();enable();el('occupation-search').focus();});
  el('occupation-region').addEventListener('change',()=>{pendingExample=false;invalidate();updateRegions();enable();});
  for(const id of ['occupation-code','occupation-peer'])el(id).addEventListener('change',()=>{pendingExample=false;invalidate();enable();});
  el('occupation-example-waikato-auckland').addEventListener('click',openExample);
  el('occupation-review').addEventListener('click',review);el('occupation-retry').addEventListener('click',initialize);
  el('occupation-export-profile').addEventListener('click',()=>download(false));el('occupation-export-compare').addEventListener('click',()=>download(true));
  new MutationObserver(translate).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  function start(view){if(!started&&(view==='occupation'||view==='all'||location.hash==='#occupation-title')){started=true;initialize();}}
  window.addEventListener('skillspulse:viewchange',e=>start(e.detail?.view));window.addEventListener('hashchange',()=>start(document.documentElement.dataset.activeView));
  translate();start(document.documentElement.dataset.activeView);
})();
