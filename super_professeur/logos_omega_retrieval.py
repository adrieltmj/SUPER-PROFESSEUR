"""Scoped bilingual concept retrieval using curated aliases and lexical ranking.

No embedding model, external network access, documentary claim admission, or
neural capability claim. Returns abstention for unsupported/ambiguous queries.
"""
import math
import json
import re
import unicodedata
from collections import Counter
from .logos_omega_knowledge import graph,learning_path,digest

ALIASES={
    "integer_arithmetic":("calcul entier","operations entieres","integer operations","whole number arithmetic","addition soustraction"),
    "rational_number":("nombre rationnel","fraction irreductible","numerateur denominateur","rational number","simplest form of a fraction","fraction simplification"),
    "fraction_addition":("addition de fractions","somme de fractions","denominateur commun","fraction addition","add fractions","common denominator","sum of fractions"),
    "linear_equation":("equation lineaire","equation du premier degre","isoler inconnue","isoler x","linear equation","solve for x","isolate variable","first degree equation"),
    "mean":("moyenne arithmetique","valeur moyenne","calcul moyenne","arithmetic mean","average of numbers","average value","mean of numbers"),
    "rectangle_area":("aire rectangle","aire du rectangle","surface rectangulaire","rectangle area","rectangular surface","area of a rectangle"),
    "physical_units":("unites physiques","conversion unites","conversion des unites","analyse dimensionnelle","physical units","unit conversion","dimensional analysis"),
    "kinetic_energy":("energie cinetique","energie du mouvement","energie de mouvement","kinetic energy","energy of motion","moving object energy"),
    "ohm_law":("loi ohm","loi d ohm","tension courant resistance","ohm s law","ohm law","voltage current resistance","electrical resistance law")
}
STOP=set("a an and are as au aux avec by c ce ces comment d dans de des do du en est et for from how i il in is l la le les me my of on or par pour que quel quelle quels quelles qui s se sur the to un une what which with x y".split())

def tokens(text):
    norm=unicodedata.normalize("NFKD",text.casefold())
    return re.findall(r"[a-z0-9]+","".join(c for c in norm if not unicodedata.combining(c)))

def terms(text):
    return {w for w in tokens(text) if w not in STOP and len(w)>1 and not w.isdigit()}

def phrase_present(query,phrase):
    p=tokens(phrase)
    return bool(p) and any(query[i:i+len(p)]==p for i in range(len(query)-len(p)+1))

def index():
    nodes=graph()
    if set(nodes)!=set(ALIASES):
        raise RuntimeError("Alias coverage mismatch")
    entries={}
    for k,node in nodes.items():
        phrases=ALIASES[k]+(node["fr"]["title"],node["en"]["title"])
        primary=set().union(*(terms(s) for s in phrases))
        secondary=terms(node["fr"]["rule"]+" "+node["en"]["rule"])
        entries[k]=(phrases,primary,secondary)
    frequency=Counter(w for _,primary,secondary in entries.values() for w in primary|secondary)
    return nodes,entries,{w:math.log(1+(len(nodes)-df+.5)/(df+.5)) for w,df in frequency.items()}

def search(query,*,language="fr",limit=3):
    if type(query) is not str or not 1<=len(query)<=256 or language not in ("fr","en") or type(limit) is not int or not 1<=limit<=9:
        raise ValueError("Invalid retrieval request")
    query_tokens=tokens(query)
    q=terms(query)
    nodes,entries,idf=index()
    ranks=[]
    for k,(phrases,primary,secondary) in entries.items():
        exact=[p for p in phrases if phrase_present(query_tokens,p)]
        overlap=q&primary
        # No matches on rule text alone. Require a scoped concept name/alias.
        if not exact and len(overlap)<2:
            continue
        score=4*max((len(terms(p)) for p in exact),default=0)
        score+=sum(idf[w] for w in overlap)
        score+=.25*sum(idf[w] for w in q&secondary-primary)
        ranks.append((score,k,sorted(overlap),exact))
    ranks.sort(key=lambda r:(-r[0],r[1]))
    if not ranks:
        return {"status":"unsupported","matches":[],"training_eligible":False}
    exact_ids=[r[1] for r in ranks if r[3]]
    unrelated=any(a not in learning_path(b,nodes) and b not in learning_path(a,nodes)
                  for i,a in enumerate(exact_ids) for b in exact_ids[i+1:])
    if unrelated or (len(ranks)>1 and ranks[0][0]-ranks[1][0]<1.0):
        return {"status":"ambiguous","candidates":[r[1] for r in ranks[:limit]],
                "matches":[],"training_eligible":False}
    # Return one confident scoped concept; no loosely related documents.
    s,k,overlap,exact=ranks[0]
    body=nodes[k][language]
    result={"concept_id":k,"title":body["title"],"rule":body["rule"],
            "source":nodes[k]["source"],"matched_terms":overlap,
            "matched_aliases":exact,"rank_score":round(s,6),
            "concept_sha256":digest(nodes[k]),"external_validation":False,
            "learning_path":[{"concept_id":p,**nodes[p][language]} for p in learning_path(k,nodes)]}
    return {"status":"matched","matches":[result],"training_eligible":False,
            "retrieval_method":"curated_bilingual_alias_lexical","neural_embedding":False}

def context(query,*,language="fr",max_chars=1800):
    if type(max_chars) is not int or not 128<=max_chars<=4096:
        raise ValueError("Context budget out of bounds")
    result=search(query,language=language)
    if result["status"]!="matched":
        return {**result,"context":[]}
    hit=result["matches"][0]
    blocks=[]
    used=2
    for p in reversed(hit["learning_path"]):
        block={"concept_id":p["concept_id"],"title":p["title"],"rule":p["rule"],
               "source":"repository-authored scoped foundational rule",
               "external_validation":False}
        size=len(json.dumps(block,ensure_ascii=False,separators=(",",":")))+bool(blocks)
        if used+size>max_chars:
            if not blocks:
                return {"status":"budget_exceeded","matches":[],"context":[],"training_eligible":False}
            continue
        used+=size
        blocks.append(block)
    return {**result,"context":list(reversed(blocks)),"context_chars":used,
            "context_char_budget":max_chars,"documentary_claims_included":False}
