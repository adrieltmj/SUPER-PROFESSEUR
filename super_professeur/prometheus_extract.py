"""Deterministic, traceable candidates, not semantic comprehension or validation."""
import re
from collections import Counter

WORD=re.compile(r"[^\W\d_][^\W_]{3,}",re.UNICODE)
STOP=set("avec dans pour cette sont comme nous vous leur leurs that this from with were have been which these those using used into results étude entre ainsi alors plus moins même also".split())
# Only explicitly marked LaTeX or bounded equation-like lines. Never evaluate.
MATH=re.compile(r"(?<!\\)\$\$([^\n]{1,400}?)\$\$|(?<![\\$])\$([^$\n]{1,200}?)\$(?!\$)|\\\(([^\n]{1,200}?)\\\)|\\\[([^\n]{1,400}?)\\\]")
EQUATION=re.compile(r"(?m)^[ \t]*[A-Za-zα-ωΑ-Ω][A-Za-z0-9α-ωΑ-Ω_ \t().^*/+-]{0,39}[ \t]*=[ \t]*[A-Za-z0-9α-ωΑ-Ω_ \t().^*/+-]{1,160}$")

def extract(text):
    if not isinstance(text,str) or len(text)>20000:
        raise ValueError("Invalid text")
    counts=Counter()
    first={}
    for m in WORD.finditer(text):
        key=m[0].casefold()
        if key in STOP:
            continue
        counts[key]+=1
        first.setdefault(key,m.span())
    terms=[{"term":k,"occurrences":n,"start":first[k][0],"end":first[k][1],"excerpt":text[slice(*first[k])]} for k,n in sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:30]]
    found={}
    for pattern in (MATH,EQUATION):
        for m in pattern.finditer(text):
            if any(m.start()<end and m.end()>start for start,end in found):
                continue
            found[m.span()]={"start":m.start(),"end":m.end(),"excerpt":m[0]}
            if len(found)>=40:
                break
        if len(found)>=40:
            break
    return {"concept_candidates":terms,"equation_candidates":[found[k] for k in sorted(found)],"method":"lexical_heuristics_v1","scientific_claim_verified":False}
