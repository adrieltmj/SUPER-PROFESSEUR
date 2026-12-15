"""Small deterministic sparse vectors, not trained semantic embeddings."""
from collections import Counter
import math
import re
import unicodedata

VERSION="tfidf-bilingual-v1"
STOP=set("the a an of for in is are to from by and or with le la les un une des du de et en dans pour par sur est sont".split())
ALIASES={
    "energie":"energy","energies":"energy","cinétique":"kinetic","cinetique":"kinetic",
    "vitesse":"velocity","acceleration":"acceleration","masse":"mass",
    "force":"force","gravite":"gravity","gravitation":"gravity",
    "quantique":"quantum","mecanique":"mechanics","mouvement":"motion",
    "temperature":"temperature","pression":"pressure","cellule":"cell",
    "cellules":"cell","genetique":"genetics","equation":"equation",
}

def features(text):
    s=unicodedata.normalize("NFKD",text.casefold())
    s="".join(c for c in s if not unicodedata.combining(c))
    return Counter(ALIASES.get(t,t) for t in re.findall(r"[^\W_]+",s) if t not in STOP and len(t)>1)

def idf(counters):
    df=Counter()
    for c in counters:
        df.update(c.keys())
    return {t:1+math.log((1+len(counters))/(1+n)) for t,n in df.items()}

def vector(counts,weights):
    raw={t:(1+math.log(n))*weights[t] for t,n in counts.items() if t in weights}
    norm=math.sqrt(sum(x*x for x in raw.values()))
    return {t:x/norm for t,x in raw.items()} if norm else {}

def cosine(a,b):
    return min(1.0,max(0.0,sum(v*b.get(t,0.0) for t,v in a.items())))

def rank(query,items,limit=10):
    # Each item contains an exact excerpt and its provenance.
    counters=[features(item["excerpt"]) for item in items]
    weights=idf(counters)
    q=vector(features(query),weights)
    results=[]
    for item,c in zip(items,counters):
        score=cosine(q,vector(c,weights))
        if score>0:
            results.append({**item,"similarity":round(score,8),"method":VERSION})
    return sorted(results,key=lambda r:(-r["similarity"],r["doi"],r["start"]))[:limit]

def compare(a,b):
    counts=[features(a),features(b)]
    weights=idf(counts)
    av,bv=[vector(c,weights) for c in counts]
    shared=sorted(av.keys() & bv.keys(),key=lambda t:(-av[t]*bv[t],t))[:20]
    return {"similarity":round(cosine(av,bv),8),"shared_term_candidates":shared,
            "method":VERSION,"agreement_verified":False,"scientific_claim_verified":False}
