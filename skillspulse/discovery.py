"""Read-only publication candidate discovery for the official due calendar; no downloads or imports."""
from __future__ import annotations
from html.parser import HTMLParser
import re,urllib.request,urllib.parse,urllib.error

EXPECTED={
 'stats-lms':('https://www.stats.govt.nz/information-releases/labour-market-statistics-december-2026-quarter/','Labour market statistics: December 2026 quarter','december-2026'),
 'stats-bed':('https://www.stats.govt.nz/information-releases/business-employment-data-december-2026-quarter/','Business employment data: December 2026 quarter','december-2026'),
 'mbie-report-snapshot':('https://www.mbie.govt.nz/business-and-employment/employment-and-skills/labour-market-reports-data-and-analysis/jobs-online','Overview of key results – Year ended December 2026 quarter','december-2026')}

class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        old,new=urllib.parse.urlsplit(req.full_url),urllib.parse.urlsplit(newurl)
        if new.scheme!='https' or new.hostname!=old.hostname or new.username or new.password or new.port not in {None,443}:raise urllib.error.HTTPError(req.full_url,code,'cross-host redirect refused',headers,fp)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

class PublicationHTML(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.headings=[];self.links=[];self._heading=None;self._link=None
    def handle_starttag(self,tag,attrs):
        if tag in {'title','h1','h2'}:self._heading=[]
        if tag=='a':self._link=dict(attrs).get('href')
    def handle_data(self,data):
        if self._heading is not None:self._heading.append(data)
    def handle_endtag(self,tag):
        if tag in {'title','h1','h2'} and self._heading is not None:self.headings.append(' '.join(self._heading));self._heading=None
        if tag=='a' and self._link:self.links.append(self._link);self._link=None

def normalize(s):return re.sub(r'[^a-z0-9]+',' ',s.casefold()).strip()
def inspect_page(dataset,html):
    url,title,period=EXPECTED[dataset];p=PublicationHTML();p.feed(html);expected=normalize(title)
    if not any(expected in normalize(h) for h in p.headings):return {'status':'heading_not_confirmed','candidate_links':[]}
    approved=[];host=urllib.parse.urlsplit(url).hostname
    for link in p.links:
        try:
            u=urllib.parse.urlsplit(urllib.parse.urljoin(url,link));path=u.path.casefold()
            if u.scheme=='https' and u.hostname==host and not u.username and not u.password and u.port in {None,443} and period in path and (path.endswith(('.zip','.csv','.xlsx','.pdf')) or (path.startswith('/dmsdocument/') and path.endswith('-pdf'))):approved.append(u.geturl())
        except ValueError:continue
    # A matching heading plus a source link is just a candidate for manual release review.
    return {'status':'publication_candidate' if approved else 'heading_found_no_download','candidate_links':sorted(set(approved))[:12]}

def probe_due(calendar,reader=None):
    reader=reader or fetch_page;out=[]
    for item in calendar:
        record=item.copy();dataset=item['dataset']
        if item['status']!='check_publisher':record.update(discovery='not_due',candidate_links=[])
        else:
            url,_,_=EXPECTED[dataset];record['candidate_page']=url
            try:
                html=reader(url);result=inspect_page(dataset,html);record.update(discovery=result['status'],candidate_links=result['candidate_links'])
            except urllib.error.HTTPError as e:record.update(discovery='access_blocked' if e.code in {401,403,429} else 'not_found' if e.code==404 else 'network_unavailable',candidate_links=[])
            except (OSError,ValueError,UnicodeError):record.update(discovery='network_or_response_unavailable',candidate_links=[])
        out.append(record)
    return out

def fetch_page(url):
    if url not in {x[0] for x in EXPECTED.values()}:raise ValueError('unapproved URL')
    opener=urllib.request.build_opener(SameHostRedirect());req=urllib.request.Request(url,headers={'User-Agent':'SkillsPulse NZ public release metadata check','Accept':'text/html'})
    with opener.open(req,timeout=15) as r:
        if r.status!=200 or r.headers.get_content_type()!='text/html':raise ValueError('unexpected publisher response')
        data=r.read(2_000_001)
        if len(data)>2_000_000:raise ValueError('publisher page too large')
        return data.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')
