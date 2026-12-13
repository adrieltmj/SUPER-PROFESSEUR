"""Experimental bounded lexical retrieval; not a neural model or production route."""
from collections import Counter
import math
from .knowledge import terms

# Pedagogical filler, not evidence of relevance.
FILLER = frozenset("explique expliquer definition definir comprendre donne donner notion principe signifie fonctionne fonctionnement pourquoi quel quelle quels quelles exemple exemples peux peut voudrais savoir difference differences entre lorsque faut bien voici c d l s t n m qu".split())
# Explicit, conservative equivalences. No unrestricted stemming or fuzzy matching.
EQUIVALENTS = (
    ("adn","dna"), ("arn","rna"), ("ia","intelligence artificielle"),
    ("recursion","recursive","recursif","recursive"), ("bfs","largeur"),
    ("dfs","profondeur"), ("apprentissage automatique","machine learning"),
    ("ecart type","standard deviation"), ("retour de mesure","feedback"),
    ("courant alternatif","alternating current"), ("surapprentissage","overfitting"),
    ("gradient","gradients"), ("phoneme","phonemes"), ("neurone","neurones"),
    ("enzyme","enzymes"), ("probabilite","probabilites"), ("orbite","orbites"),
    ("equation","equations"), ("derivee","derivees"), ("fonction","fonctions"),
    ("dictionnaire","dictionnaires"), ("generateur","generateurs"),
    ("variable","variables"), ("atome","atomes"), ("particule","particules"),
    ("resistance","resistances"), ("condensateur","condensateurs"),
    ("chromosome","chromosomes"), ("espece","especes"), ("roche","roches"),
    ("algorithme","algorithmes"), ("vecteur","vecteurs"),
)
def units(text):
    words=terms(text)-FILLER
    # Match multiword aliases only if every constituent is present.
    for group in EQUIVALENTS:
        variants=[set(x.split()) for x in group]
        if any(v<=words for v in variants):
            words.add("alias:"+group[0])
    return words

def rank_documents(docs,query,domain=None,limit=3):
    if not 1<=len(query)<=300 or not 1<=limit<=20:
        raise ValueError("Invalid retrieval bounds")
    docs=[d for d in docs if d.status=="curated_reference" and (not domain or d.domain==domain)]
    q=units(query)
    if not q or not docs:
        return []
    fields=[(d,units(d.title),units(d.body)) for d in docs]
    freq=Counter(token for _,title,body in fields for token in title|body)
    scores=[]
    for doc,title,body in fields:
        matches=q&(title|body)
        if not matches:
            continue
        # Penalize unsupported query terms, but do not infer facts from aliases.
        weights={x:math.log(1+(len(docs)-freq[x]+0.5)/(freq[x]+0.5)) for x in matches}
        title_score=sum(weights[x] for x in sorted(matches & title))
        body_score=sum(weights[x] for x in sorted(matches & body))
        coverage=len(matches)/len(q)
        score=(3*title_score+body_score)*(0.5+0.5*coverage)
        # Require at least two matching non-alias tokens or a distinctive single match.
        literal=matches & {x for x in q if not x.startswith("alias:")}
        rare=any(freq[x]<=max(2,len(docs)//8) for x in matches)
        if not rare and len(literal)<2 and not (literal & title and len(q)==1):
            continue
        scores.append((score,doc,coverage,sorted(matches)))
    scores.sort(key=lambda x:(-round(x[0],12),x[1].id))
    return [{"document":doc.public(),"score":round(score,6),"query_coverage":round(coverage,4),
             "matched_terms":matched,"independently_validated":False}
            for score,doc,coverage,matched in scores[:limit]]
