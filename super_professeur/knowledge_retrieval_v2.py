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
    ("proactif","proactive","proactifs","proactives"),
    ("retroactif","retroactive","retroactifs","retroactives"),
    ("longueur","longueurs"),
    ("longitudinal","longitudinale","longitudinaux","longitudinales"),
    ("relatif","relative","relatifs","relatives"),
    ("variation","variations"),
)
def tokens(text):
    folded=unicodedata.normalize("NFKD",text.casefold())
    folded="".join(c for c in folded if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+",folded)

# Preserve adjacency; ignored words break phrases rather than creating artificial ones.
PATTERNS=tuple(sorted(
    ((tuple(tokens(variant)),"alias:"+group[0]) for group in ALIASES for variant in group),
    key=lambda x:(-len(x[0]),x[1],x[0])))

def normalized_sequence(text):
    sequence=tokens(text)
    result=[]
    i=0
    while i<len(sequence):
        for parts,key in PATTERNS:
            if tuple(sequence[i:i+len(parts)])==parts:
                result.append(key)
                i+=len(parts)
                break
        else:
            word=sequence[i]
            result.append(None if word in STOP or word in FILLER or word in EXTRA_STOP else word)
            i+=1
    return result

def units(text):
    return set(normalized_sequence(text))-{None}

def phrases(text):
    sequence=normalized_sequence(text)
    return {(a,b) for a,b in zip(sequence,sequence[1:]) if a is not None and b is not None}

def clean_query(query):
    # Only strip conversational prefixes, not the word "mot" inside a real linguistic question.
    words=tokens(query)
    prefixes=(
        ("que","veut","dire","le","mot"),
        ("que","veut","dire","le","terme"),
        ("que","veut","dire"),
        ("qu","est","ce","que"),
    )
    for prefix in prefixes:
        if tuple(words[:len(prefix)])==prefix:
            return " ".join(words[len(prefix):])
    return query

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
    query=clean_query(query)
    q=units(query)
    query_phrases=phrases(query)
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
        phrase_hits=query_phrases&(phrases(doc.title)|phrases(doc.body))
        # Reward exact adjacent content terms, not arbitrary word co-occurrence.
        phrase_score=sum(min(idf[a],idf[b]) for a,b in sorted(phrase_hits) if a in idf and b in idf)
        score=(3*title_score+body_score+2*phrase_score)*(0.4+0.6*coverage)
        if q==title:
            score*=1.5
        ranked.append((score,doc,coverage,sorted(match),sorted(phrase_hits)))
    ranked.sort(key=lambda r:(-round(r[0],12),r[1].id))
    return [{"document":d.public(),"score":round(s,6),"weighted_coverage":round(c,4),
             "matched_terms":m,"matched_phrases":[list(p) for p in p_hits],"independently_validated":False}
            for s,d,c,m,p_hits in ranked[:limit]]
