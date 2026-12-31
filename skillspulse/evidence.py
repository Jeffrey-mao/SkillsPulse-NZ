"""Freeze a statistical report against its exact displayed result and session-signed focus."""
from __future__ import annotations
import hashlib,hmac,json,re
from .insights import evidence_facts

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
def digest(answer):return hashlib.sha256(canonical({k:v for k,v in answer.items() if k!='evidence_digest'})).hexdigest()
def decorate(answer):return answer|{'evidence_digest':digest(answer)}
def proof(key,answer_digest,focus,mode):
    if mode not in {'local_model','deterministic'}:raise ValueError('unknown evidence mode')
    signed=hmac.new(key,canonical([answer_digest,focus,mode]),hashlib.sha256).hexdigest()
    return mode+'.'+signed

def check_proof(key,answer,focus,receipt):
    if not isinstance(focus,str) or not isinstance(receipt,str) or not re.fullmatch(r'(local_model|deterministic)\.[0-9a-f]{64}',receipt):raise ValueError('invalid evidence focus proof')
    mode=receipt.split('.',1)[0];expected=proof(key,digest(answer),focus,mode)
    if not hmac.compare_digest(receipt,expected):raise ValueError('stale or altered evidence focus proof')
    fact=next((x for x in evidence_facts(answer) if x['id']==focus),None)
    if fact is None:raise ValueError('unsupported evidence focus')
    return fact,mode
