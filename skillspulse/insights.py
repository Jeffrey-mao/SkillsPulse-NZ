"""Optional local LLM chooses an evidence focus; it cannot generate facts, SQL or links."""
from __future__ import annotations
import json,os,re,threading,urllib.request,urllib.error
from dataclasses import dataclass,field
from .questions import answer

def strict_json(data):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError('duplicate JSON field')
            out[k]=v
        return out
    def nonfinite(value):raise ValueError('nonfinite JSON value')
    return json.loads(data,object_pairs_hook=unique,parse_constant=nonfinite)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, 'local model redirects disabled', headers, fp)

@dataclass(frozen=True)
class LocalModel:
    port: int
    name: str
    api_key: str=field(repr=False)
    timeout: float=20.0
    def __post_init__(self):
        if not 1024<=self.port<=65535 or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,100}',self.name):
            raise ValueError('Invalid local model configuration')
        if not 0.1<=self.timeout<=45:raise ValueError('Invalid local model timeout')
        if not re.fullmatch(r'[A-Za-z0-9_.~-]{16,256}',self.api_key):raise ValueError('Set a random local model API key (16+ characters)')
    @classmethod
    def from_env(cls):
        port=os.environ.get('SKILLSPULSE_MODEL_PORT','')
        if not port:return None
        return cls(int(port),os.environ.get('SKILLSPULSE_MODEL_NAME','qwen2.5-0.5b-instruct'),os.environ.get('SKILLSPULSE_MODEL_KEY',''))
    def choose(self, facts):
        # Only already-verified aggregate statistical evidence goes to a loopback model.
        # No original question, personal information, user-provided URLs or unbounded generated text.
        choices=[f['id'] for f in facts]
        payload={'model':self.name,'temperature':0,'max_tokens':50,'stream':False,'response_format':{'type':'json_object','schema':{'type':'object','properties':{'focus':{'type':'string','enum':choices}},'required':['focus'],'additionalProperties':False}},'messages':[
            {'role':'system','content':'You are a statistical evidence prioritizer. Select the most notable supported comparison from the evidence, or latest if there is no comparison. Return only a JSON object with the single key focus and an exact allowed id. Never generate facts, prose, code or commands.'},
            {'role':'user','content':json.dumps({'allowed':choices,'evidence':[{k:v for k,v in f.items() if k not in {'message_en','message_zh'}} for f in facts]},ensure_ascii=False)}]}
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        req=urllib.request.Request(f'http://127.0.0.1:{self.port}/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','Accept':'application/json','Authorization':'Bearer '+self.api_key},method='POST')
        with opener.open(req,timeout=self.timeout) as resp:
            if resp.status!=200:raise ValueError('model response status')
            raw=resp.read(65537)
            if len(raw)>65536:raise ValueError('model response exceeds limit')
        raw_choice=strict_json(raw)['choices'][0]['message']['content']
        if not isinstance(raw_choice,str) or len(raw_choice)>256:raise ValueError('model response content')
        selection=strict_json(raw_choice)
        if not isinstance(selection,dict) or set(selection)!={'focus'} or selection['focus'] not in choices:raise ValueError('model returned unsupported evidence id')
        return selection['focus']

# Per-process limit: deterministic service remains accessible during local inference.
_MODEL_LOCK=threading.Lock()

def evidence_facts(a):
    if a['status']!='ok':return []
    s,o=a['selection'],a['observation']; metric=s['metric'];scope=s['scope'];unit=s['unit'];n=o['value'];v=format(n,',')
    facts=[{'id':'latest','period':o['period'],'value':n,'unit':unit,'metric':metric,'scope':scope,'message_en':f'{scope}: {metric}, {o["period"]} = {v} ({unit}).','message_zh':f'{scope}：{o["period"]} 官方公布值为 {v}（{unit}）。'}]
    for key,c in a['comparisons'].items():
        change=c['change'];u=c['unit'];v=f'{change:+.5f}'.rstrip('0').rstrip('.')
        label={'quarter_on_quarter':('Quarter-on-quarter','环比'),'year_on_year':('Same quarter a year earlier','同比'),'four_quarter_year_on_year':('Four matching quarters, year-on-year','四季度合计同比')}[key]
        if key=='four_quarter_year_on_year':
            # These are derived four-quarter sums of the same actual series, not single-quarter observations.
            current=format(c['current_four_quarter_sum'],',');prior=format(c['value'],',')
            en=f'Four matching quarters, year-on-year: sum of four actual quarters ending {o["period"]} = {current} {unit}; four quarters ending {c["period"]} = {prior} {unit}; change {v} percent.'
            zh=f'四季度合计同比：截至 {o["period"]} 的四个实际季度合计 {current}（{unit}）；截至 {c["period"]} 的四个实际季度合计 {prior}（{unit}）；变化 {v}%。'
        else:
            en=f'{label[0]}: {v} {u} compared with {c["period"]}.'
            zh=f'{label[1]}：相较 {c["period"]} 变化 {v} '+('个百分点。' if u=='percentage points' else '%。')
        facts.append({'id':key,'period':o['period'],'comparison_period':c['period'],'change':change,'unit':u,'metric':metric,'scope':scope,'message_en':en,'message_zh':zh})
    return facts

def insight(db,question,model=None):
    a=answer(db,question);facts=evidence_facts(a)
    result={'answer':a,'mode':'deterministic','reason':'query_unsupported','focus':None,'facts':facts}
    if not facts:return result
    # Deterministic fallback prioritizes published YoY comparison, never fabricates missing evidence.
    priority=('year_on_year','four_quarter_year_on_year','quarter_on_quarter','latest')
    result['focus']=next(x for x in priority if any(f['id']==x for f in facts))
    if model is None:result['reason']='model_disabled';return result
    if not _MODEL_LOCK.acquire(blocking=False):
        result['reason']='model_busy';return result
    try:
        focus=model.choose(facts)
        if not isinstance(focus,str) or focus not in [f['id'] for f in facts]:raise ValueError('invalid model choice')
        result.update(mode='local_model',reason='validated_evidence_choice',focus=focus,model=model.name)
    except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError):
        result['reason']='model_unavailable_or_invalid'
    finally:_MODEL_LOCK.release()
    return result
