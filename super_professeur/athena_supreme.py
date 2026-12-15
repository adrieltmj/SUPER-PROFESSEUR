"""Private criterion-based practice, cross-context transfer and delayed assessment."""
import json
import secrets
import time
from fractions import Fraction as F
from .science import canonical,digest
from .math_tools import rational

SKILLS=("proportionality","critical","design")
DAY=86400

def exercise(skill,k,transfer=False):
    if skill not in SKILLS or type(k) is not int or not 2<=k<=30:raise ValueError("Invalid practice parameters")
    if skill=="proportionality":
        if transfer:
            return {"question":f"Un appareil idéal consomme {3*k} J en 3 secondes à puissance constante. Calcule sa puissance et sa consommation en 7 secondes.",
                    "units":{"rate":"W","result":"J"},"expected":{"rate":str(k),"result":str(7*k)},
                    "hint":"Divise l'énergie par la durée.","method":"Trouver le taux unitaire, puis le multiplier par la nouvelle quantité."}
        return {"question":f"Trois objets identiques coûtent {3*k} unités monétaires. Trouve le prix unitaire et le prix de cinq objets.",
                "units":{"rate":"unité monétaire/objet","result":"unité monétaire"},"expected":{"rate":str(k),"result":str(5*k)},
                "hint":"Divise le prix total par trois.","method":"Le prix total est proportionnel à la quantité si le prix unitaire est constant."}
    if skill=="critical":
        if transfer:
            # Distinct context and relative weights; require a signed correction.
            return {"question":f"Deux lots contiennent {k} et {2*k} pièces. Leurs masses moyennes sont 3 g et 9 g. Un collègue annonce 6 g pour la moyenne globale. Calcule la moyenne réelle et la correction signée.",
                    "units":{"mean":"g","correction":"g"},"expected":{"mean":"7","correction":"1"},
                    "hint":"Pondère chaque moyenne par son effectif.","method":"La moyenne globale doit pondérer les moyennes de groupe par leurs effectifs."}
        n,m=k,k+1;u,v=k,k+4;mean=F(n*u+m*v,n+m);naive=F(u+v,2)
        return {"question":f"Deux classes de {n} et {m} élèves ont des moyennes de {u} et {v}. Calcule la vraie moyenne globale puis l'écart signé avec leur moyenne simple.",
                "units":{"mean":"point","correction":"point"},"expected":{"mean":str(mean),"correction":str(mean-naive)},
                "hint":"Reconstitue les deux sommes.","method":"Un contre-exemple numérique suffit à réfuter la règle de la moyenne simple lorsque les effectifs diffèrent."}
    if transfer:
        return {"question":f"Conçois deux boîtes rectangulaires de volume {24*k**3} cm³ et de surface totale au plus {60*k*k} cm². Fournis trois dimensions pour chacune. Une permutation des dimensions ne compte pas comme un autre modèle.",
                "units":{s:"cm" for s in ("a","b","c","d","e","f")},"volume":str(24*k**3),"max_surface":str(60*k*k),
                "hint":"Compare deux décompositions du volume en trois facteurs.","method":"Vérifier volume, surface et différence de forme; cela ne certifie pas la fabrication."}
    return {"question":f"Propose deux rectangles d'aire {12*k*k} cm² et de périmètre au plus {16*k} cm, non équivalents par rotation.",
            "units":{s:"cm" for s in ("a","b","c","d")},"area":str(12*k*k),"max_perimeter":str(16*k),
            "hint":"Cherche des paires de facteurs de l'aire.","method":"Vérifier chaque contrainte puis comparer les formes, et non simplement leur orientation."}

def grade(task,answers):
    if not isinstance(answers,dict) or set(answers)!=set(task["units"]):raise ValueError("All requested fields required")
    try:v={k:rational(x) for k,x in answers.items()}
    except ValueError:return {"correct":False,"checks":{"valid_numbers":False}}
    if "expected" in task:checks={k:v[k]==F(x) for k,x in task["expected"].items()}
    elif "area" in task:
        a,b,c,d=(v[k] for k in "abcd");A,P=F(task["area"]),F(task["max_perimeter"])
        checks={"positive":min(v.values())>0,"area_1":a*b==A,"area_2":c*d==A,
                "perimeter_1":2*(a+b)<=P,"perimeter_2":2*(c+d)<=P,"distinct":sorted((a,b))!=sorted((c,d))}
    else:
        a,b,c,d,e,f=(v[k] for k in "abcdef");V,S=F(task["volume"]),F(task["max_surface"])
        checks={"positive":min(v.values())>0,"volume_1":a*b*c==V,"volume_2":d*e*f==V,
                "surface_1":2*(a*b+a*c+b*c)<=S,"surface_2":2*(d*e+d*f+e*f)<=S,
                "distinct":sorted((a,b,c))!=sorted((d,e,f))}
    return {"correct":all(checks.values()),"checks":checks}

class Supreme:
    def __init__(self,store,clock=time.time,draw=secrets.randbelow):self.store,self.clock,self.draw=store,clock,draw
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS athena_supreme (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,skill TEXT NOT NULL,payload TEXT NOT NULL,checksum TEXT NOT NULL,created INTEGER NOT NULL,assisted INTEGER NOT NULL DEFAULT 0,initial_correct INTEGER,transfer_at INTEGER,transfer_correct INTEGER,transfer_answered_at INTEGER)")
            db.execute("CREATE INDEX IF NOT EXISTS athena_supreme_owner ON athena_supreme(owner,skill)")
    def _read(self,db,owner,ident):
        r=db.execute("SELECT * FROM athena_supreme WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if r is None:raise LookupError("Practice unavailable")
        data=json.loads(r["payload"])
        if digest(data)!=r["checksum"] or data["skill"]!=r["skill"]:raise RuntimeError("Practice integrity mismatch")
        return r,data
    def _view(self,r,data,now):
        phase="initial" if r["initial_correct"] is None else "completed" if r["transfer_correct"] is not None else "transfer" if now>=r["transfer_at"] else "waiting"
        task=data[phase] if phase in ("initial","transfer") else None
        return {"id":r["id"],"skill":r["skill"],"phase":phase,"question":task["question"] if task else None,
                "required_units":task["units"] if task else {},"transfer_at":r["transfer_at"],"initial_assisted":bool(r["assisted"]),
                "initial_correct":None if r["initial_correct"] is None else bool(r["initial_correct"]),
                "transfer_correct":None if r["transfer_correct"] is None else bool(r["transfer_correct"]),"autonomy_certified":False}
    def profile(self,owner):
        with self.store.connect() as db:
            rows=db.execute("SELECT * FROM athena_supreme WHERE owner=? ORDER BY created,id",(owner,)).fetchall()
        now=int(self.clock());groups=[]
        for skill in SKILLS:
            items=[r for r in rows if r["skill"]==skill];done=[r for r in items if r["transfer_correct"] is not None]
            good=[r for r in done if r["initial_correct"] and not r["assisted"] and r["transfer_correct"]]
            distinct=len({json.loads(r["payload"])["initial"]["question"] for r in good})
            evidence=len(done)>=3 and len(items)==len(done) and distinct>=3 and 5*len(good)>=4*len(done)
            last=max((r["transfer_answered_at"] for r in good),default=0)
            groups.append({"skill":skill,"issued":len(items),"completed":len(done),"independent_pairs_correct":len(good),
                           "distinct_initial_successes":distinct,"pending":len(items)-len(done),"signal":"cross_context_practice_evidence" if evidence else "practice_needed",
                           "review_due":not evidence or now>=last+7*DAY})
        return {"skills":groups,"all_retained_attempts_counted":True,"external_help_detected":False,
                "intelligence_measured":False,"general_autonomy_certified":False}
    def plan(self,owner,minutes=30):
        if type(minutes) is not int or not 10<=minutes<=90:raise ValueError("Expected 10–90 minutes")
        profile=self.profile(owner);rows=sorted(profile["skills"],key=lambda r:(r["pending"]>0,not r["review_due"],r["distinct_initial_successes"],r["skill"]))
        chosen=[r for r in rows if not r["pending"]][:min(3,minutes//10)]
        return {"minutes":minutes,"activities":[{"skill":r["skill"],"minutes":minutes//len(chosen)+(i<minutes%len(chosen)),
            "sequence":["independent_attempt","optional_hint","method_feedback","cross_context_transfer_after_24h"]} for i,r in enumerate(chosen)],
            "pending_review":[r["skill"] for r in rows if r["pending"]],"profile":profile,"neural_personalization":False}
    def start(self,owner,skill):
        k=self.draw(29)+2;j=2+(k-2+1+self.draw(28))%29
        data={"skill":skill,"initial":exercise(skill,k),"transfer":exercise(skill,j,True)}
        ident=secrets.token_urlsafe(24);now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM athena_supreme WHERE owner=?",(owner,)).fetchone()[0]>=100:raise ValueError("History capacity reached")
            if db.execute("SELECT 1 FROM athena_supreme WHERE owner=? AND skill=? AND transfer_correct IS NULL",(owner,skill)).fetchone():raise ValueError("Complete pending practice first")
            db.execute("INSERT INTO athena_supreme(id,owner,skill,payload,checksum,created) VALUES(?,?,?,?,?,?)",(ident,owner,skill,canonical(data),digest(data),now))
            r,d=self._read(db,owner,ident);return self._view(r,d,now)
    def get(self,owner,ident):
        with self.store.connect() as db:
            r,d=self._read(db,owner,ident);return self._view(r,d,int(self.clock()))
    def hint(self,owner,ident):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");r,d=self._read(db,owner,ident)
            if r["initial_correct"] is not None:raise ValueError("Hints only during initial practice")
            db.execute("UPDATE athena_supreme SET assisted=1 WHERE owner=? AND id=?",(owner,ident))
            return {"hint":d["initial"]["hint"],"assisted":True}
    def submit(self,owner,ident,answers):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");r,d=self._read(db,owner,ident)
            phase=self._view(r,d,now)["phase"]
            if phase not in ("initial","transfer"):raise ValueError("No active assessment")
            task=d[phase];result=grade(task,answers)
            if phase=="initial":
                db.execute("UPDATE athena_supreme SET initial_correct=?,transfer_at=? WHERE owner=? AND id=?",(int(result["correct"]),now+DAY,owner,ident))
            else:
                db.execute("UPDATE athena_supreme SET transfer_correct=?,transfer_answered_at=? WHERE owner=? AND id=?",(int(result["correct"]),now,owner,ident))
            r,d=self._read(db,owner,ident)
            return result|{"method":task["method"],"reference":task.get("expected"),"next":self._view(r,d,now),"proof_of_independent_work":False}
    def clear(self,owner):
        with self.store.connect() as db:return db.execute("DELETE FROM athena_supreme WHERE owner=?",(owner,)).rowcount
