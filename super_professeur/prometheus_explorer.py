"""Local bibliographic review planning; metadata is never scientific evidence."""
import hashlib
import json
import re
import unicodedata
from urllib.parse import quote


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()


def tokens(value):
    value=unicodedata.normalize('NFKD',value.casefold())
    return set(re.findall(r'[a-z0-9]+',''.join(c for c in value if not unicodedata.combining(c))))-{'the','and','of','in','de','des','du','et','la','le','les','en'}


def review_queue(science, question, limit=5):
    """Read the existing local Science.search API; never fetch external content."""
    if not isinstance(question,str) or not 2<=len(question.strip())<=300 or len(question)>300 or not tokens(question):
        raise ValueError('Invalid research question')
    if type(limit) is not int or not 1<=limit<=20:
        raise ValueError('Invalid review limit')
    rows=science.search(question.strip(),limit=20)
    if not isinstance(rows,list) or len(rows)>20:
        raise ValueError('Invalid bibliography batch')
    fields={'doi','title','year','kind','source','provider','status','scientific_claim_verified','sha256'}
    seen=set(); ranked=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!=fields:
            raise ValueError('Invalid bibliography schema')
        data={k:v for k,v in row.items() if k!='sha256'}
        doi,title,year,kind=(row[k] for k in ('doi','title','year','kind'))
        if not isinstance(doi,str) or not re.fullmatch(r'10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]{1,300}',doi) or doi!=doi.lower():
            raise ValueError('Invalid DOI')
        if not isinstance(title,str) or not title.strip() or len(title)>500 or not isinstance(kind,str) or len(kind)>80:
            raise ValueError('Invalid metadata')
        if year is not None and (type(year) is not int or not 1000<=year<=2200):
            raise ValueError('Invalid year')
        if row['source']!='https://doi.org/'+quote(doi,safe='/') or row['provider']!='crossref' or row['status']!='metadata_only' or row['scientific_claim_verified'] is not False or digest(data)!=row['sha256'] or doi in seen:
            raise ValueError('Metadata integrity or duplicate failure')
        seen.add(doi)
        matches=sorted(tokens(question)&tokens(title))
        if matches:
            ranked.append((len(matches),doi,dict(metadata=data,metadata_sha256=row['sha256'],matched_terms=matches,full_text_read=False,retraction_status='unknown',source_authenticated=False,scientific_claim_verified=False)))
    selected=[r for _,_,r in sorted(ranked,key=lambda v:(-v[0],v[1]))[:limit]]
    report=dict(protocol='prometheus-local-review-v1',question=question.strip(),references=selected,
                status='metadata_review_pending' if selected else 'no_matching_local_metadata',
                next_checks=['obtain_full_text_with_permission','check_corrections_and_retractions','examine_methods_and_data','seek_independent_replication'],
                scope='local bibliography only',literature_coverage_complete=False,novelty_verified=False,
                automatic_teaching=False,training_authorized=False,network_authorized=False)
    return dict(report,report_sha256=digest(report))
