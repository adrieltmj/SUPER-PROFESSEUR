"""Experimental cross-domain retrieval with phrase-aware aliases and query abstention.

V1 scoring is unchanged apart from stable near-tie ordering. No API routing or neural training.
"""
from collections import Counter
import math
import re
import unicodedata
from .knowledge import STOP
from .knowledge_retrieval_candidate import FILLER, EQUIVALENTS

EXTRA_STOP=frozenset("ce cet cette ces ceci cela ca il ils elle elles on nous vous tu je me moi mon ma mes ton ta tes son sa ses leur leurs se ne pas plus ainsi aussi donc alors avec sans sur sous vers par fait faire dis dit moi svp merci pourrait pourriez pouvez aide aider question sujet chose choses".split())
# Keep meaningful operators such as "non" and domain-specific single symbols.
ALIASES=tuple(group for group in EQUIVALENTS if group[0] not in {"bfs","dfs","recursion"})+(
    ("bfs","parcours en largeur","breadth first search"),
    ("dfs","parcours en profondeur","depth first search"),
    ("recursion","recursif","recursive","recursivite"),
    ("ecart type","ecart-type"),
    ("atp","adenosine triphosphate"),
    ("rc","resistance condensateur"),
)
def tokens(text):
    folded=unicodedata.normalize("NFKD",text.casefold())
    folded="".join(c for c in folded if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+",folded)

def units(text):
    sequence=tokens(text)
    # Normalize exact phrases before removing stop words. Prefer longest matches.
    patterns=[]
    for group in ALIASES:
        for variant in group:
            parts=tokens(variant)
            if parts:
                patterns.append((parts,"alias:"+group[0]))
    patterns.sort(key=lambda x:(-len(x[0]),x[1],x[0]))
    result=set()
    i=0
    while i<len(sequence):
        for parts,key in patterns:
            if sequence[i:i+len(parts)]==parts:
                result.add(key)
                i+=len(parts)
                break
        else:
            word=sequence[i]
            if word not in STOP and word not in FILLER and word not in EXTRA_STOP:
                result.add(word)
            i+=1
    return result

def rank_documents(docs,query,domain=None,limit=3):
    if not 1<=len(query)<=300 or not 1<=limit<=20:
        raise ValueError("Invalid retrieval bounds")
    # Resolve revisions before applying evidence filters, preventing resurrection.
    latest={}
    for doc in docs:
        previous=latest.get(doc.id)
        if previous is None or doc.revision>previous.revision:
            latest[doc.id]=doc
        elif doc.revision==previous.revision and doc.digest!=previous.digest:
            raise ValueError("Conflicting document revisions")
    docs=[d for d in latest.values() if d.status=="curated_reference" and (not domain or d.domain==domain)]
    q=units(query)
    if not q or not docs:
        return []
    fields=[(d,units(d.title),units(d.body)) for d in docs]
    frequency=Counter(x for _,title,body in fields for x in title|body)
    known=q&frequency.keys()
    if not known:
        return []
    # For short queries, insist on at least half of content terms being supported.
    if len(q)<=3 and len(known)*2<len(q):
        return []
    idf={x:math.log(1+(len(docs)-frequency[x]+0.5)/(frequency[x]+0.5)) for x in known}
    total=sum(idf[x] for x in sorted(known))
    ranked=[]
    for doc,title,body in fields:
        match=known&(title|body)
        if not match:
            continue
        title_hits=match&title
        # Generic single body-only matches are insufficient.
        if len(match)==1 and not title_hits and frequency[next(iter(match))]>max(2,len(docs)//12):
            continue
        coverage=sum(idf[x] for x in sorted(match))/total
        title_score=sum(idf[x] for x in sorted(title_hits))
        body_score=sum(idf[x] for x in sorted(match&body))
        score=(3*title_score+body_score)*(0.4+0.6*coverage)
        if q==title:
            score*=1.5
        ranked.append((score,doc,coverage,sorted(match)))
    ranked.sort(key=lambda r:(-round(r[0],12),r[1].id))
    return [{"document":d.public(),"score":round(s,6),"weighted_coverage":round(c,4),
             "matched_terms":m,"independently_validated":False} for s,d,c,m in ranked[:limit]]
