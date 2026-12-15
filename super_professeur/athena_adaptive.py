"""Private adaptive learning evidence; no claims of certified mastery."""
import secrets
import time
from fractions import Fraction
from .math_tools import rational
from .science import digest

DAY=86400
SKILLS={
    "arithmetic":("Calcul rationnel",()),
    "equations":("Équations linéaires",("arithmetic",)),
    "speed":("Vitesse moyenne",("arithmetic",)),
    "energy":("Énergie cinétique",("equations","speed")),
    "electricity":("Loi d'Ohm",("arithmetic",)),
    "algorithm":("Boucles et opérations",("arithmetic",)),
}

def exercise(skill,level,a,b):
    if skill not in SKILLS or level not in (1,2):
        raise ValueError("Unknown skill or level")
    if skill=="arithmetic":
        if level==1:return f"Calcule {a} + {b}.",str(a+b),"Additionne les deux nombres."
        return f"Calcule {a}/{b} + 1/{b}.",str(Fraction(a+1,b)),"Additionne les numérateurs ; conserve le dénominateur commun."
    if skill=="equations":
        if level==1:return f"Résous {a}x = {a*b}. Donne x.",str(b),"Divise les deux membres par le coefficient de x."
        return f"Résous {a}x + {b} = {a*b+b}. Donne x.",str(b),"Soustrais le terme constant, puis divise par le coefficient de x."
    if skill=="speed":
        if level==1:return f"Un mobile parcourt {a*b} m en {b} s. Donne sa vitesse moyenne en m/s.",str(a),"Divise la distance totale par la durée."
        return f"Un mobile parcourt {a*b} m puis {b} m en {a+b} s au total. Donne sa vitesse moyenne en m/s.",str(Fraction(a*b+b,a+b)),"Additionne les distances puis divise par la durée totale."
    if skill=="energy":
        if level==1:return f"Une masse de {a} kg se déplace à {b} m/s. En mécanique classique, donne son énergie cinétique en J.",str(Fraction(a*b*b,2)),"Utilise E = mv²/2."
        return f"Une masse de {a} kg passe de {b} à {b+1} m/s. En mécanique classique, donne la variation d'énergie cinétique en J.",str(Fraction(a*(2*b+1),2)),"Calcule les deux énergies puis soustrais l'énergie initiale de la finale."
    if skill=="electricity":
        if level==1:return f"Une résistance idéale de {a} ohms est parcourue par {b} A. Donne la tension en V.",str(a*b),"Utilise U = RI."
        return f"Deux résistances idéales de {a} et {b} ohms sont en série sous {a*b} V. Donne le courant en A.",str(Fraction(a*b,a+b)),"Additionne les résistances en série puis utilise I = U/R."
    if level==1:return f"Une boucle effectue {a} itérations de {b} opérations. Donne le nombre total d'opérations.",str(a*b),"Multiplie les itérations par les opérations par itération."
    return f"Deux boucles imbriquées effectuent {a} et {b} itérations ; le corps interne contient {a} opérations. Donne le total.",str(a*a*b),"Multiplie les deux nombres d'itérations et le nombre d'opérations internes."

def evidence(rows,now):
    # A finite recent window; assisted attempts do not qualify as unaided evidence.
    recent=list(rows)[-20:]
    unassisted=[r for r in recent if not r["hint_used"]]
    correct=[r for r in unassisted if r["correct"]]
    distinct=len({r["question_hash"] for r in correct})
    span=correct[-1]["answered"]-correct[0]["answered"] if correct else 0
    advanced=len({r["question_hash"] for r in correct if r["level"]==2})
    retention=distinct>=4 and advanced>=2 and len(correct)*5>=len(unassisted)*4 and span>=DAY
    latest=correct[-1]["answered"] if correct else None
    due=latest+3*DAY if retention else now
    return {"attempts_recent":len(recent),"unassisted_attempts":len(unassisted),"unassisted_correct":len(correct),
            "distinct_correct":distinct,"advanced_distinct_correct":advanced,"span_seconds":span,
            "signal":"retention_evidence" if retention else "practice_needed",
            "review_due":now>=due,"review_at":due,"mastery_certified":False}

class Athena:
    def __init__(self,store,clock=time.time,draw=secrets.randbelow):
        self.store,self.clock,self.draw=store,clock,draw

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS athena_exercises (id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, skill TEXT NOT NULL, level INTEGER NOT NULL, question TEXT NOT NULL, question_hash TEXT NOT NULL, answer TEXT NOT NULL, hint TEXT NOT NULL, expires INTEGER NOT NULL, hint_used INTEGER NOT NULL DEFAULT 0, answered INTEGER, correct INTEGER)")
            db.execute("CREATE INDEX IF NOT EXISTS athena_owner_skill ON athena_exercises(owner,skill,answered)")

    def _profile(self,db,owner,now):
        result={}
        for skill,(title,prereqs) in SKILLS.items():
            rows=db.execute("SELECT level,question_hash,hint_used,answered,correct FROM athena_exercises WHERE owner=? AND skill=? AND answered IS NOT NULL ORDER BY answered DESC,rowid DESC LIMIT 20",(owner,skill)).fetchall()
            result[skill]={"skill":skill,"title":title,"prerequisites":list(prereqs),**evidence(reversed(rows),now)}
        for skill,row in result.items():
            row["prerequisites_ready"]=all(result[p]["signal"]=="retention_evidence" and not result[p]["review_due"] for p in row["prerequisites"])
        return result

    def profile(self,owner):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN")
            result=self._profile(db,owner,now)
        eligible=[r for r in result.values() if r["prerequisites_ready"]]
        eligible.sort(key=lambda r:(not r["review_due"],r["signal"]=="retention_evidence",r["attempts_recent"],r["skill"]))
        chosen=eligible[0]
        return {"skills":list(result.values()),"recommended_skill":chosen["skill"],
                "recommended_level":2 if chosen["distinct_correct"]>=2 else 1,
                "scope":"bounded_recent_practice_evidence","mastery_certified":False,
                "general_intelligence_measured":False}

    def issue(self,owner,skill,level):
        if skill not in SKILLS or type(level) is not int or level not in (1,2):
            raise ValueError("Invalid skill or level")
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM athena_exercises WHERE owner=? AND answered IS NULL AND expires<=?",(owner,now))
            if db.execute("SELECT count(*) FROM athena_exercises WHERE owner=? AND answered IS NULL",(owner,)).fetchone()[0]>=5:
                raise ValueError("Too many active exercises")
            if db.execute("SELECT count(*) FROM athena_exercises WHERE owner=?",(owner,)).fetchone()[0]>=1000:
                raise ValueError("History capacity reached; clear before further practice")
            # Explicit practice of any skill is allowed; recommendation is not a lock.
            q,a,h=exercise(skill,level,self.draw(40)+2,self.draw(40)+2)
            ident=secrets.token_urlsafe(24)
            db.execute("INSERT INTO athena_exercises(id,owner,skill,level,question,question_hash,answer,hint,expires) VALUES(?,?,?,?,?,?,?,?,?)",(ident,owner,skill,level,q,digest(q),a,h,now+900))
        return {"id":ident,"skill":skill,"level":level,"question":q,"expires_in":900}

    def hint(self,owner,ident):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT hint FROM athena_exercises WHERE id=? AND owner=? AND answered IS NULL AND expires>?",(ident,owner,now)).fetchone()
            if row is None:raise LookupError("Exercise unavailable")
            db.execute("UPDATE athena_exercises SET hint_used=1 WHERE id=? AND owner=?",(ident,owner))
        return {"hint":row["hint"],"assisted":True}

    def submit(self,owner,ident,response):
        if not isinstance(response,str) or not 1<=len(response)<=64:
            raise ValueError("Invalid answer")
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM athena_exercises WHERE id=? AND owner=? AND answered IS NULL AND expires>?",(ident,owner,now)).fetchone()
            if row is None:raise LookupError("Exercise unavailable")
            try:correct=rational(response.strip().replace(",","."))==rational(row["answer"])
            except ValueError:correct=False
            db.execute("UPDATE athena_exercises SET answered=?,correct=? WHERE id=? AND owner=?",(now,int(correct),ident,owner))
        return {"correct":correct,"assisted":bool(row["hint_used"]),"expected":row["answer"],
                "method":row["hint"],"skill":row["skill"],"mastery_certified":False}

    def history(self,owner):
        with self.store.connect() as db:
            rows=db.execute("SELECT skill,level,answered,correct,hint_used FROM athena_exercises WHERE owner=? AND answered IS NOT NULL ORDER BY answered DESC,rowid DESC LIMIT 30",(owner,)).fetchall()
        return {"attempts":[{"skill":r["skill"],"level":r["level"],"answered":r["answered"],"correct":bool(r["correct"]),"assisted":bool(r["hint_used"])} for r in rows],"scope":"latest_30_scored_attempts","mastery_certified":False}
    def clear(self,owner):
        with self.store.connect() as db:
            return db.execute("DELETE FROM athena_exercises WHERE owner=?",(owner,)).rowcount
