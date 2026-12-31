"""First-screen published national indicators. No cross-source arithmetic or forecasts."""
from .questions import answer

HEADLINES=[('unemployment','NZ unemployment rate'),('employment','NZ employment rate'),('hourly','NZ average hourly earnings'),('jobs','NZ filled jobs')]

def overview(db):
    result=[]
    for id,q in HEADLINES:
        a=answer(db,q);obs=a['observation'];selection=a['selection'];source=a['source']
        result.append({'id':id,'query':q,'status':a['status'],'period':obs['period'] if obs else None,'value':obs['value'] if obs else None,'unit':selection['unit'] if selection else None,'adjustment':selection['adjustment'] if selection else None,'comparisons':a['comparisons'],'source_title':source['title'] if source else None,'source_url':source['source_url'] if source else None,'source_sha256':source['sha256'] if source else None,'notes':selection['caveat'] if selection else None})
    return result
