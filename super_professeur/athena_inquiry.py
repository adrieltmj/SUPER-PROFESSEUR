"""Safe educational inquiry, prospective measurement and delayed transfer."""
import json
import time
import secrets
from fractions import Fraction as F
from .science import canonical,digest
from .math_tools import rational
from .cosmos_compute import number

KINDS=("experiment","design","critical")
DAY=86400

def seal(data):return data|{"report_sha256":digest(data)}

def experiment_plan(object_length,prediction,tolerance):
    L,p,t=map(number,(object_length,prediction,tolerance))
    if L<=0 or p<=0 or t<0:raise ValueError("Positive lengths and nonnegative tolerance required")
    # Desk-scale ruler exercise only; no hazardous or automated actuation.
    data={"protocol":"ruler_repeatability_v1","declared_reference_cm":str(L),"predicted_mean_cm":str(p),
          "tolerance_cm":str(t),"replicates":3,
          "instructions":["Choisir un objet immobile et inoffensif.","Mesurer trois fois avec une règle, sans modifier l'objet.","Noter chaque lecture en cm avant de calculer la moyenne."],
          "reference_independently_verified":False,"experiment_performed":False}
    return data|{"commitment_sha256":digest(data)}

def experiment_review(plan,readings):
    if not isinstance(plan,dict):raise ValueError("Invalid plan")
    try:expected=experiment_plan(plan["declared_reference_cm"],plan["predicted_mean_cm"],plan["tolerance_cm"])
    except KeyError as exc:raise ValueError("Incomplete plan") from exc
    if plan!=expected or not isinstance(readings,list) or len(readings)!=3:raise ValueError("Unchanged plan and three readings required")
    v=list(map(number,readings))
    if any(x<=0 for x in v):raise ValueError("Positive readings required")
    mean=sum(v)/3;pred=F(plan["predicted_mean_cm"]);ref=F(plan["declared_reference_cm"])
    return seal({"plan_sha256":plan["commitment_sha256"],"readings_cm":list(map(str,v)),
                 "mean_cm":str(mean),"range_cm":str(max(v)-min(v)),
                 "prediction_error_cm":str(mean-pred),"declared_reference_error_cm":str(mean-ref),
                 "prediction_within_tolerance":abs(mean-pred)<=F(plan["tolerance_cm"]),
                 "reflection":["L'étendue mesure-t-elle toutes les sources d'erreur ?","La référence est-elle étalonnée ?","Comment réduire les erreurs de lecture ?"],
                 "measurement_provenance_verified":False,"independent_timestamp_verified":False,
                 "physical_validation":False})

def challenge(kind,k):
    if kind not in KINDS or type(k) is not int or not 2<=k<=30:raise ValueError("Invalid challenge")
    if kind=="experiment":
        values=[k,k+2,k+4];p=k+1
        return {"question":f"Trois lectures simulées : {values} cm. Prédiction : {p} cm. Calcule la moyenne, l'étendue et l'écart signé moyenne moins prédiction.",
                "keys":["mean","range","residual"],"expected":{"mean":str(k+2),"range":"4","residual":"1"},
                "hint":"Additionne puis divise par trois. Compare les extrêmes, puis la moyenne à la prédiction.",
                "method":"La moyenne et l'étendue décrivent les lectures, pas la validité absolue de la mesure."}
    if kind=="critical":
        # Unequal sample sizes and different means; naive average always incorrect.
        n,m=k,k+2;u,v=k+1,k+5
        weighted=F(n*u+m*v,n+m);naive=F(u+v,2)
        return {"question":f"Un groupe de {n} mesures a une moyenne de {u} cm, un autre de {m} mesures une moyenne de {v} cm. Un élève affirme que la moyenne globale est la moyenne simple. Calcule la moyenne pondérée, la moyenne simple et leur différence signée.",
                "keys":["weighted","naive","difference"],"expected":{"weighted":str(weighted),"naive":str(naive),"difference":str(weighted-naive)},
                "hint":"Reconstitue la somme de chaque groupe à partir de son effectif.",
                "method":"Une affirmation générale doit survivre à un contre-exemple. Les groupes inégaux demandent une pondération."}
    return {"question":f"Propose deux rectangles de formes différentes, d'aire {12*k*k} mm² chacun et de périmètre au plus {16*k} mm. Donne leurs longueurs et largeurs en mm. Une rotation ne compte pas comme une autre forme.",
            "keys":["l1","w1","l2","w2"],"area":str(12*k*k),"max_perimeter":str(16*k),
            "hint":"Cherche deux paires de facteurs de l'aire. Compare les périmètres et évite les simples rotations.",
            "method":"Vérifie les contraintes de chaque solution, puis compare les formes. Ce problème n'évalue pas toute la créativité humaine."}

def grade(task,answers):
    if not isinstance(answers,dict) or set(answers)!=set(task["keys"]):raise ValueError("All requested fields required")
    try:vals={k:rational(v) for k,v in answers.items()}
    except ValueError:return {"correct":False,"checks":{"valid_numbers":False}}
    if "expected" in task:checks={k:v==F(task["expected"][k]) for k,v in vals.items()}
    else:
        x,y,z,w=(vals[k] for k in ("l1","w1","l2","w2"))
        A,P=F(task["area"]),F(task["max_perimeter"])
        checks={"positive_dimensions":min(x,y,z,w)>0,"first_area":x*y==A,"second_area":z*w==A,
                "first_perimeter":2*(x+y)<=P,"second_perimeter":2*(z+w)<=P,
                "distinct_shapes":tuple(sorted((x,y)))!=tuple(sorted((z,w)))}
    return {"correct":all(checks.values()),"checks":checks}

class Inquiry:
    def __init__(self,store,clock=time.time,draw=secrets.randbelow):
        self.store,self.clock,self.draw=store,clock,draw
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS athena_inquiry (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,kind TEXT NOT NULL,payload TEXT NOT NULL,checksum TEXT NOT NULL,created INTEGER NOT NULL,assisted INTEGER NOT NULL DEFAULT 0,initial_correct INTEGER,transfer_at INTEGER,transfer_correct INTEGER)")
            db.execute("CREATE INDEX IF NOT EXISTS athena_inquiry_owner ON athena_inquiry(owner,kind)")
    def _read(self,db,owner,ident):
        row=db.execute("SELECT * FROM athena_inquiry WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if row is None:raise LookupError("Challenge unavailable")
        data=json.loads(row["payload"])
        if digest(data)!=row["checksum"] or data["kind"]!=row["kind"]:raise RuntimeError("Challenge integrity failure")
        return row,data
    def _view(self,row,data,now):
        initial=row["initial_correct"] is None
        complete=row["transfer_correct"] is not None
        ready=not initial and not complete and now>=row["transfer_at"]
        phase="initial" if initial else "completed" if complete else "transfer" if ready else "review_wait"
        task=data["initial"] if initial else data["transfer"] if ready else None
        return {"id":row["id"],"kind":row["kind"],"phase":phase,"question":task["question"] if task else None,
                "required_fields":task["keys"] if task else [],"transfer_at":row["transfer_at"],
                "initial_assisted":bool(row["assisted"]),"initial_correct":None if initial else bool(row["initial_correct"]),
                "transfer_correct":bool(row["transfer_correct"]) if complete else None,"general_autonomy_certified":False}
    def start(self,owner,kind):
        k=self.draw(29)+2;j=2+(k-2+1+self.draw(28))%29
        data={"kind":kind,"initial":challenge(kind,k),"transfer":challenge(kind,j)}
        ident=secrets.token_urlsafe(24);now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM athena_inquiry WHERE owner=?",(owner,)).fetchone()[0]>=60:raise ValueError("History capacity reached")
            if db.execute("SELECT count(*) FROM athena_inquiry WHERE owner=? AND transfer_correct IS NULL",(owner,)).fetchone()[0]>=6:raise ValueError("Active challenge capacity reached")
            db.execute("INSERT INTO athena_inquiry(id,owner,kind,payload,checksum,created) VALUES(?,?,?,?,?,?)",
                       (ident,owner,kind,canonical(data),digest(data),now))
            row,data=self._read(db,owner,ident)
            return self._view(row,data,now)
    def get(self,owner,ident):
        with self.store.connect() as db:
            row,data=self._read(db,owner,ident);return self._view(row,data,int(self.clock()))
    def hint(self,owner,ident):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");row,data=self._read(db,owner,ident)
            if row["initial_correct"] is not None:raise ValueError("Hints only before initial submission")
            db.execute("UPDATE athena_inquiry SET assisted=1 WHERE owner=? AND id=?",(owner,ident))
            return {"hint":data["initial"]["hint"],"assisted":True}
    def submit(self,owner,ident,answers):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");row,data=self._read(db,owner,ident)
            if row["transfer_correct"] is not None:raise ValueError("Challenge completed")
            initial=row["initial_correct"] is None
            if not initial and now<row["transfer_at"]:raise ValueError("Transfer not yet available")
            task=data["initial" if initial else "transfer"];result=grade(task,answers)
            if initial:
                db.execute("UPDATE athena_inquiry SET initial_correct=?,transfer_at=? WHERE owner=? AND id=?",
                           (int(result["correct"]),now+DAY,owner,ident))
            else:
                db.execute("UPDATE athena_inquiry SET transfer_correct=? WHERE owner=? AND id=?",
                           (int(result["correct"]),owner,ident))
            row,data=self._read(db,owner,ident)
            return result|{"method":task["method"],"reference":task.get("expected"),"next":self._view(row,data,now)}
    def assessment(self,owner):
        with self.store.connect() as db:
            rows=db.execute("SELECT kind,assisted,initial_correct,transfer_correct FROM athena_inquiry WHERE owner=?",(owner,)).fetchall()
        groups={}
        for kind in KINDS:
            all_rows=[r for r in rows if r["kind"]==kind]
            done=[r for r in all_rows if r["transfer_correct"] is not None]
            success=sum(bool(r["initial_correct"]) and not r["assisted"] and bool(r["transfer_correct"]) for r in done)
            groups[kind]={"issued":len(all_rows),"completed":len(done),"unaided_initial_and_transfer_correct":success}
        evidence=all(g["completed"]>=2 and g["issued"]==g["completed"] and g["unaided_initial_and_transfer_correct"]*5>=4*g["completed"] for g in groups.values())
        return seal({"groups":groups,"signal":"bounded_delayed_transfer_evidence" if evidence else "more_evidence_needed",
                     "includes_all_retained_challenges":True,"history_deletion_can_bias_results":True,
                     "external_assistance_monitored":False,"general_autonomy_certified":False,"intelligence_measured":False})
    def clear(self,owner):
        with self.store.connect() as db:
            return db.execute("DELETE FROM athena_inquiry WHERE owner=?",(owner,)).rowcount
