"""Optional semantic retrieval diagnostic, not a deployed or fine-tuned model."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from .knowledge import SEEDS
from .knowledge_retrieval_v2 import rank_documents as lexical

MODEL="intfloat/multilingual-e5-small"
REVISION="d829207ab28e6a5fb3aafb5d4c44111b8146db32"
# Fixed experimental values; similarity is not a calibrated probability.
RRF_K=20
DENSE_MIN=0.82
DENSE_GAP=0.02

def stable_rank(scores):
    if any(not math.isfinite(v) for v in scores.values()):
        raise ValueError("Nonfinite score")
    return sorted(scores,key=lambda key:(-round(scores[key],8),key))

def fuse(lexical_ids,dense_ids):
    if len(set(lexical_ids))!=len(lexical_ids) or len(set(dense_ids))!=len(dense_ids):
        raise ValueError("Duplicate ranking IDs")
    scores={}
    for ranking in (lexical_ids,dense_ids):
        for i,ident in enumerate(ranking,1):
            scores[ident]=scores.get(ident,0)+1/(RRF_K+i)
    return stable_rank(scores)

def choose_hybrid(lexical_ids,scores,limit=3):
    if not 1<=limit<=20:
        raise ValueError("Invalid limit")
    dense_ids=stable_rank(scores)
    if not dense_ids:
        return []
    # Do not override lexical abstention unless the dense signal is distinctive.
    if not lexical_ids:
        top=scores[dense_ids[0]]
        gap=top-scores[dense_ids[1]] if len(dense_ids)>1 else 0
        return dense_ids[:1] if top>=DENSE_MIN and gap>=DENSE_GAP else []
    if not set(lexical_ids)<=scores.keys():
        raise ValueError("Lexical candidate outside eligible corpus")
    return fuse(lexical_ids,dense_ids[:10])[:limit]

class Encoder:
    def __init__(self,allow_download=False):
        import torch
        from transformers import AutoModel,AutoTokenizer
        torch.set_num_threads(2)
        self.torch=torch
        kwargs=dict(revision=REVISION,trust_remote_code=False,local_files_only=not allow_download)
        self.tokenizer=AutoTokenizer.from_pretrained(MODEL,**kwargs)
        self.model=AutoModel.from_pretrained(MODEL,use_safetensors=True,**kwargs).cpu().eval()
    def encode(self,texts,prefix):
        if prefix not in ("query: ","passage: ") or not 1<=len(texts)<=1000:
            raise ValueError("Invalid encoding batch")
        vectors=[]
        for i in range(0,len(texts),8):
            batch=self.tokenizer([prefix+t for t in texts[i:i+8]],padding=True,truncation=True,max_length=512,return_tensors="pt")
            with self.torch.inference_mode():
                hidden=self.model(**batch).last_hidden_state
                mask=batch["attention_mask"].unsqueeze(-1)
                pooled=(hidden*mask).sum(1)/mask.sum(1).clamp(min=1)
                normalized=self.torch.nn.functional.normalize(pooled,p=2,dim=1)
            if not self.torch.isfinite(normalized).all():
                raise ValueError("Nonfinite embedding")
            vectors.append(normalized)
        return self.torch.cat(vectors,dim=0)

# New editorial paraphrases; no labels passed to search. Not an external benchmark.
CASES=(
 ("math-geometric-series","Additionner une infinité de termes obtenus en multipliant chaque fois par une même fraction inférieure à un."),
 ("physics-continuity","Un tuyau se rétrécit : pourquoi l'eau accélère-t-elle si aucun liquide ne s'échappe ?"),
 ("python-dictionaries","Associer des clés à des objets et retrouver une valeur grâce à sa clé."),
 ("research-negative-results","Pourquoi publier aussi les expériences qui ne confirment pas la prédiction ?"),
 ("stats-clt","Pourquoi une moyenne de nombreux tirages indépendants devient approximativement gaussienne ?"),
 ("chem-lechatelier","Comment un mélange à l'équilibre réagit-il quand on ajoute un réactif ?"),
 ("bio-osmosis","Passage de l'eau à travers une barrière qui retient certains solutés."),
 ("astro-infrared","Observer le rayonnement de régions froides invisibles en lumière visible."),
 ("earth-infiltration","Pourquoi une partie de la pluie pénètre dans le sol au lieu de couler en surface ?"),
 ("ai-tokenization","Découper une phrase en unités numériques avant de la donner à un modèle de langue."),
 ("logic-modus-ponens","Une proposition implique une autre et la première est vraie : que déduire ?"),
 ("neuro-synapse","Comment une cellule nerveuse transmet un message chimique à sa voisine ?"),
 ("econ-supply","Comment la quantité que les vendeurs proposent dépend du prix ?"),
 ("eng-plasticity","Un matériau garde sa nouvelle forme après retrait de la charge."),
 ("algo-dijkstra","Trouver les chemins minimaux à partir d'un sommet avec des coûts positifs."),
 ("env-biodiversity","Variété du vivant aux niveaux des gènes, espèces et milieux."),
 ("quant-photon","Pourquoi l'énergie d'un grain de lumière augmente avec sa fréquence ?"),
 ("rel-simultaneity","Deux événements distants se produisent au même instant pour un observateur mais pas pour un autre."),
 ("elec-capacitance","Quelle grandeur relie la charge électrique stockée à la tension appliquée ?"),
 ("robot-feedback","Corriger la commande d'un robot en mesurant l'écart entre sa position et sa cible."),
 ("cog-retrieval","S'exercer à rappeler le cours sans regarder ses notes."),
 ("hist-newton","Unifier les lois des mouvements terrestres et célestes grâce à une même attraction."),
 ("cosmo-darkenergy","Quelle composante du modèle cosmologique explique l'accélération de l'expansion ?"),
 ("elecgen-inductance","Énergie stockée dans le champ magnétique d'une bobine parcourue par un courant."),
 ("health-kidney","Quel organe filtre le plasma et ajuste la composition du liquide tubulaire ?"),
 ("ling-morphology","Étudier les petites unités de forme et de sens qui composent les mots."),
 ("phil-justification","Quelles raisons soutiennent une croyance et pourquoi ne garantissent-elles pas sa vérité ?"),
)
NEGATIVES=("Explique-moi ceci.","Que signifie le mot vrimolux ?","Merci pour ton aide.","Qu'est-ce que le zendarion ?",
           "Comment fonctionne la photosynthèse sur une planète imaginaire nommée Zorbax ?",
           "Quel est le cours du cuivre aujourd'hui ?","Quel est le résultat du match de ce soir ?","Quelle est la capitale du Zimborex ?")
# Last four contain plausible topical terms but no answer in this local corpus.
def run(encoder):
    docs=sorted((d for d in SEEDS if d.status=="curated_reference"),key=lambda d:d.id)
    ids=[d.id for d in docs]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate corpus")
    passages=encoder.encode([d.title+"\n"+d.body for d in docs],"passage: ")
    queries=[q for _,q in CASES]+list(NEGATIVES)
    embeddings=encoder.encode(queries,"query: ")
    similarity=(embeddings@passages.T).tolist()
    records=[]
    for i,q in enumerate(queries):
        expected=CASES[i][0] if i<len(CASES) else None
        scores=dict(zip(ids,similarity[i]))
        old=[r["document"]["id"] for r in lexical(docs,q,limit=10)]
        dense=stable_rank(scores)
        hybrid=choose_hybrid(old,scores)
        records.append({"query":q,"expected":expected,"lexical":old[:3],"dense":dense[:3],"hybrid":hybrid,
                        "dense_top_score":scores[dense[0]],"dense_gap":scores[dense[0]]-scores[dense[1]]})
    positives=records[:len(CASES)];negatives=records[len(CASES):]
    summary={}
    for name in ("lexical","dense","hybrid"):
        summary[name]={"top1":sum(r[name][:1]==[r["expected"]] for r in positives),
                       "top3":sum(r["expected"] in r[name] for r in positives),
                       "abstentions":sum(not r[name] for r in negatives)}
    lost=[r["expected"] for r in positives if r["lexical"][:1]==[r["expected"]] and r["hybrid"][:1]!=[r["expected"]]]
    a,b=summary["lexical"],summary["hybrid"]
    return {"model":MODEL,"revision":REVISION,"documents":len(ids),
            "corpus_sha256":hashlib.sha256("".join(d.digest for d in docs).encode()).hexdigest(),
            "positive_cases":len(positives),"negative_cases":len(negatives),"scores":summary,
            "lost_lexical_top1":lost,"diagnostic_gate":not lost and b["top1"]>a["top1"] and b["top3"]>=a["top3"] and b["abstentions"]>=a["abstentions"],
            "records":records,"scope":"internal editorial diagnostic; not independent, no factual correctness measure",
            "training_performed":False,"automatic_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if not args.allow_download:
        p.error("Explicit model download permission required")
    report=run(Encoder(True))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="records"},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
