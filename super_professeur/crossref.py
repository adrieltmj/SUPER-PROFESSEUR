"""Operator-triggered Crossref search; fixed endpoint, bounded metadata only."""
import json
import urllib.request
from urllib.parse import urlencode
from .science import Publication

BASE="https://api.crossref.org/works"
MAX_BYTES=262144

class AcquisitionError(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise AcquisitionError("Redirect forbidden")

def fetch(url):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    request=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"SuperProfesseur/0.4 (educational metadata prototype)"})
    try:
        with opener.open(request,timeout=15) as response:
            data=response.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise AcquisitionError("Response exceeds bound")
        return json.loads(data)
    except (OSError,ValueError) as exc:
        raise AcquisitionError("Crossref unavailable or malformed response") from exc

def acquire(query,rows=10,transport=fetch):
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(rows) is not int or not 1<=rows<=20:
        raise ValueError("Invalid acquisition bounds")
    # No full text, abstracts, author data or arbitrary destination.
    url=BASE+"?"+urlencode({"query.bibliographic":query,"rows":rows,"select":"DOI,title,published,type"})
    data=transport(url)
    if not isinstance(data,dict) or not isinstance(data.get("message"),dict):
        raise AcquisitionError("Invalid response envelope")
    items=data["message"].get("items")
    if not isinstance(items,list) or len(items)>rows:
        raise AcquisitionError("Invalid item count")
    result=[]
    seen=set()
    for item in items:
        if not isinstance(item,dict): continue
        try:
            doi=item["DOI"].strip().lower()
            titles=item["title"]
            if not isinstance(titles,list) or not titles or not isinstance(titles[0],str):
                continue
            title=titles[0].strip()
            published=item.get("published",{})
            if not isinstance(published,dict):
                continue
            date=published.get("date-parts",[])
            if not isinstance(date,list) or (date and not isinstance(date[0],list)):
                continue
            year=date[0][0] if date and date[0] else None
            pub=Publication(doi,title,year,item.get("type","unknown"))
        except (KeyError,IndexError,AttributeError,TypeError,ValueError):
            continue
        if doi not in seen:
            result.append(pub);seen.add(doi)
    return result
