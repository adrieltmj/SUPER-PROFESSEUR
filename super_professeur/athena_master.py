"""Private evidence-guided advanced practice, not an IQ or diploma assessment."""
import json
import secrets
import time
from fractions import Fraction as F
from .science import canonical,digest
from .math_tools import rational
from .cosmos_compute import system
from .cosmos_calculus import calculus
from .cosmos_design import solid

MODULES={
    "calculus":("Calcul différentiel et intégral",("arithmetic","equations"),"university"),
    "linear_algebra":("Algèbre linéaire",("arithmetic","equations"),"university"),
    "mechanics":("Bilan mécanique",("arithmetic","energy"),"university"),
    "electrical":("Dimensionnement électrique idéal",("arithmetic","electricity"),"professional"),
    "technical_design":("Métré et conception technique",("arithmetic",),"professional"),
    "algorithm":("Analyse de complexité élémentaire",("arithmetic","algorithm"),"professional"),
}
TRACKS={"university":("calculus","linear_algebra","mechanics"),
        "professional":("technical_design","electrical","algorithm"),
        "mixed":tuple(MODULES)}

def task(module,level,a,b):
    if module not in MODULES or type(level) is not int or level not in (1,2) or any(type(x) is not int or not 2<=x<=20 for x in (a,b)):
        raise ValueError("Invalid exercise parameters")
    if module=="calculus":
        p=[str(b),str(a),"1"] if level==1 else [str(b),str(a),"0","1"]
        r=calculus(p,"0",str(a),str(b))
        question=f"Pour P(x) de coefficients croissants {p}, calcule P'({b}) et l'intégrale de 0 à {a}."
        answers={"derivative":r["derivative_at"],"integral":r["definite_integral"]}
        units={"derivative":"1","integral":"1"}
        hints=["Dérive chaque monôme.","Intègre chaque monôme puis évalue la primitive aux bornes."]
    elif module=="linear_algebra":
        matrix=[["1",str(a)],[str(b),"1"]] if level==1 else [[str(a),"1"],["1",str(b)]]
        x,y=F(a),F(b);rhs=[str(F(m[0])*x+F(m[1])*y) for m in matrix]
        r=system(matrix,rhs)
        question=f"Résous A(x,y)=b pour A={matrix} et b={rhs}. Donne x, y et le déterminant de A."
        answers={"x":r["particular_solution"][0],"y":r["particular_solution"][1],"determinant":r["determinant"]}
        units={k:"1" for k in answers}
        hints=["Calcule le déterminant.","Élimine une inconnue, puis contrôle les deux équations."]
    elif module=="mechanics":
        mass=F(a);v1=F(b);v2=v1+level
        question=f"Une masse de {mass} kg passe de {v1} à {v2} m/s. Calcule les énergies cinétiques initiale et finale puis leur variation."
        answers={"initial":str(mass*v1*v1/2),"final":str(mass*v2*v2/2),"variation":str(mass*(v2*v2-v1*v1)/2)}
        units={k:"J" for k in answers}
        hints=["Applique E=mv²/2 à chaque état.","Soustrais l'énergie initiale de l'énergie finale."]
    elif module=="electrical":
        voltage=F(a);r1=F(b);r2=F(b+level)
        resistance=r1+r2;current=voltage/resistance
        question=f"Deux résistances idéales de {r1} et {r2} ohms en série sous {voltage} V. Calcule la résistance totale, le courant et la puissance totale."
        answers={"resistance":str(resistance),"current":str(current),"power":str(voltage*current)}
        units={"resistance":"ohm","current":"A","power":"W"}
        hints=["Additionne les résistances en série.","Applique U=RI, puis P=UI."]
    elif module=="technical_design":
        l,w,h=10*a,10*b,10*level;rho=1000
        r=solid(str(l),str(w),str(h),str(rho))
        question=f"Pièce rectangulaire {l} × {w} × {h} mm, masse volumique {rho} kg/m³. Calcule le volume, la surface totale et la masse."
        answers={"volume":r["volume_mm3"],"surface":r["surface_mm2"],"mass":r["mass_kg"]}
        units={"volume":"mm3","surface":"mm2","mass":"kg"}
        hints=["Le volume est le produit des dimensions.","Additionne les six faces et convertis le volume en m³ pour la masse."]
    else:
        question=f"Une boucle externe a {a} itérations, une interne {b}, avec {level} opérations par itération interne. Compte les itérations internes et les opérations."
        answers={"inner_iterations":str(a*b),"operations":str(a*b*level)}
        units={k:"1" for k in answers}
        hints=["Multiplie les deux nombres d'itérations.","Multiplie ensuite par le coût du corps interne."]
    return {"question":question,"answers":answers,"units":units,"hints":hints}

class Master:
    def __init__(self,store,athena,clock=time.time,draw=secrets.randbelow):
        self.store,self.athena,self.clock,self.draw=store,athena,clock,draw
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS athena_master_tasks (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,module TEXT NOT NULL,level INTEGER NOT NULL, payload TEXT NOT NULL,question_hash TEXT NOT NULL,expires INTEGER NOT NULL,hint_used INTEGER NOT NULL DEFAULT 0,answered INTEGER,correct INTEGER)")
            db.execute("CREATE INDEX IF NOT EXISTS athena_master_owner ON athena_master_tasks(owner,module,answered)")
    def profile(self,owner):
        now=int(self.clock());foundation={r["skill"]:r for r in self.athena.profile(owner)["skills"]}
        modules=[]
        with self.store.connect() as db:
            db.execute("BEGIN")
            for key,(title,prereqs,track) in MODULES.items():
                rows=db.execute("SELECT level,question_hash,hint_used,answered,correct FROM athena_master_tasks WHERE owner=? AND module=? AND answered IS NOT NULL ORDER BY answered DESC,rowid DESC LIMIT 20",(owner,key)).fetchall()
                unaided=[r for r in rows if not r["hint_used"]]
                success=[r for r in unaided if r["correct"]]
                distinct=len({r["question_hash"] for r in success})
                advanced=len({r["question_hash"] for r in success if r["level"]==2})
                span=success[0]["answered"]-success[-1]["answered"] if success else 0
                evidence=distinct>=4 and advanced>=2 and len(success)*5>=4*len(unaided) and span>=86400
                ready=all(foundation[p]["signal"]=="retention_evidence" and not foundation[p]["review_due"] for p in prereqs)
                due=not evidence or now>=success[0]["answered"]+3*86400
                modules.append({"module":key,"title":title,"track":track,"prerequisites":list(prereqs),
                                "prerequisites_ready":ready,"recent_attempts":len(rows),"unaided_correct":len(success),
                                "unaided_attempts":len(unaided),"distinct_correct":distinct,"advanced_distinct_correct":advanced,
                                "recommended_level":2 if distinct>=2 and len(success)*4>=3*len(unaided) else 1,
                                "signal":"retention_evidence" if evidence else "practice_needed","review_due":due,
                                "mastery_certified":False})
        return {"modules":modules,"scope":"observed_module_practice","intelligence_measured":False,"external_help_detected":False}
    def plan(self,owner,track="mixed",minutes=30):
        if track not in TRACKS or type(minutes) is not int or not 10<=minutes<=90:raise ValueError("Invalid course request")
        profile=self.profile(owner)
        rows=[r for r in profile["modules"] if r["module"] in TRACKS[track]]
        rows.sort(key=lambda r:(not r["prerequisites_ready"],not r["review_due"],r["distinct_correct"],r["module"]))
        ready=[r for r in rows if r["prerequisites_ready"]]
        slots=min(len(ready),3,minutes//10)
        activities=[]
        if slots:
            for i,r in enumerate(ready[:slots]):
                activities.append({"module":r["module"],"level":r["recommended_level"],
                                   "minutes":minutes//slots+(i<minutes%slots),
                                   "sequence":["attempt_independently","request_hint_if_needed","compare_method","later_practice_new_variant"]})
        else:
            foundation=self.athena.profile(owner)
            needed={p for r in rows for p in r["prerequisites"]}
            eligible=[r for r in foundation["skills"] if r["skill"] in needed and r["prerequisites_ready"] and (r["signal"]!="retention_evidence" or r["review_due"])]
            eligible.sort(key=lambda r:(not r["review_due"],r["distinct_correct"],r["skill"]))
            chosen=eligible[0] if eligible else next(r for r in foundation["skills"] if r["skill"]==foundation["recommended_skill"])
            activities=[{"foundation_skill":chosen["skill"],"level":2 if chosen["distinct_correct"]>=2 else 1,"minutes":minutes,"sequence":["foundation_practice","check_method"]}]
        data={"track":track,"minutes":minutes,"modules":rows,"activities":activities,
              "adaptation":"observed_unaided_practice_and_prerequisites","neural_personalization":False,"accreditation":False}
        return data|{"report_sha256":digest(data)}
    def issue(self,owner,module,level):
        data=task(module,level,self.draw(19)+2,self.draw(19)+2);now=int(self.clock());ident=secrets.token_urlsafe(24)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM athena_master_tasks WHERE owner=? AND answered IS NULL AND expires<=?",(owner,now))
            if db.execute("SELECT count(*) FROM athena_master_tasks WHERE owner=?",(owner,)).fetchone()[0]>=500:
                raise ValueError("History capacity reached")
            if db.execute("SELECT count(*) FROM athena_master_tasks WHERE owner=? AND answered IS NULL",(owner,)).fetchone()[0]>=3:
                raise ValueError("Active task capacity reached")
            db.execute("INSERT INTO athena_master_tasks(id,owner,module,level,payload,question_hash,expires) VALUES(?,?,?,?,?,?,?)",
                       (ident,owner,module,level,canonical(data),digest(data["question"]),now+1800))
        return {"id":ident,"module":module,"level":level,"question":data["question"],"required_answers":data["units"],"expires_in":1800}
    def hint(self,owner,ident):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT payload FROM athena_master_tasks WHERE owner=? AND id=? AND answered IS NULL AND expires>?",(owner,ident,int(self.clock()))).fetchone()
            if row is None:raise LookupError("Task unavailable")
            db.execute("UPDATE athena_master_tasks SET hint_used=1 WHERE owner=? AND id=?",(owner,ident))
        return {"hints":json.loads(row["payload"])["hints"],"assisted":True}
    def submit(self,owner,ident,answers):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM athena_master_tasks WHERE owner=? AND id=? AND answered IS NULL AND expires>?",(owner,ident,now)).fetchone()
            if row is None:raise LookupError("Task unavailable")
            data=json.loads(row["payload"])
            if not isinstance(answers,dict) or set(answers)!=set(data["answers"]):raise ValueError("Provide all required answers")
            checks={}
            for k,v in answers.items():
                try:checks[k]=rational(v)==rational(data["answers"][k])
                except ValueError:checks[k]=False
            correct=all(checks.values())
            db.execute("UPDATE athena_master_tasks SET answered=?,correct=? WHERE owner=? AND id=?",(now,int(correct),owner,ident))
        return {"correct":correct,"steps_correct":checks,"assisted":bool(row["hint_used"]),"expected":data["answers"],
                "method":data["hints"],"units":data["units"],"mastery_certified":False,"reasoning_proof_assessed":False}
    def clear(self,owner):
        with self.store.connect() as db:
            return db.execute("DELETE FROM athena_master_tasks WHERE owner=?",(owner,)).rowcount
