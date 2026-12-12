"""SOCRATES/MNEMOSYNE: one-shot randomized exercises and spaced-review signals."""
from decimal import Decimal, InvalidOperation
import secrets
import time

SKILLS={"python-variables":"Variables Python","math-equations":"Équations linéaires","physics-speed":"Vitesse moyenne"}
PREREQUISITES={"math-equations":(),"python-variables":(),"physics-speed":("math-equations",)}

class PracticeError(Exception):
    pass

class Practice:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS practice (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, skill TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL, used_at INTEGER, correct INTEGER CHECK(correct IN (0,1)))")
            db.execute("CREATE INDEX IF NOT EXISTS practice_user ON practice(user_id,skill,used_at)")

    def issue(self,user_id,skill):
        if skill not in SKILLS:
            raise PracticeError("Unknown skill")
        a=secrets.randbelow(18)+2
        b=secrets.randbelow(18)+2
        c=secrets.randbelow(7)+2
        if skill=="python-variables":
            question=f"Après x = {a}, puis x = x + {b}, quelle est la valeur de x ?"
            answer=a+b
        elif skill=="math-equations":
            question=f"Résous {c}x + {b} = {c*a+b}. Donne uniquement x."
            answer=a
        else:
            question=f"Un objet parcourt {a*b} m en {b} s. Calcule la vitesse moyenne en m/s."
            answer=a
        now=int(self.clock())
        ident=secrets.token_urlsafe(24)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM practice WHERE used_at IS NULL AND expires_at<=?",(now,))
            if db.execute("SELECT count(*) FROM practice WHERE user_id=? AND used_at IS NULL",(user_id,)).fetchone()[0]>=10:
                raise PracticeError("Too many active exercises")
            db.execute("INSERT INTO practice(id,user_id,skill,question,answer,created_at,expires_at) VALUES(?,?,?,?,?,?,?)",(ident,user_id,skill,question,str(answer),now,now+900))
        return {"id":ident,"skill":skill,"question":question,"expires_in":900,"mode":"unassisted_practice"}

    def submit(self,user_id,ident,response):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM practice WHERE id=? AND user_id=? AND used_at IS NULL AND expires_at>?",(ident,user_id,now)).fetchone()
            if not row:
                raise PracticeError("Exercise unavailable")
            try:
                n=Decimal(response.strip().replace(",","."))
                correct=n.is_finite() and n==Decimal(row["answer"])
            except InvalidOperation:
                correct=False
            db.execute("UPDATE practice SET used_at=?,correct=? WHERE id=?",(now,int(correct),ident))
        return {"correct":correct,"skill":row["skill"],"feedback":"Bonne réponse. Vérifie sur un autre exemple." if correct else "Révise la méthode avant de tenter un nouvel exercice.","mastery":"not_yet_verified"}

    def profile(self,user_id):
        now=int(self.clock())
        with self.store.connect() as db:
            rows=db.execute("SELECT skill,question,correct,used_at FROM practice WHERE user_id=? AND used_at IS NOT NULL ORDER BY used_at,id",(user_id,)).fetchall()
        result=[]
        for skill,title in SKILLS.items():
            attempts=[r for r in rows if r["skill"]==skill]
            correct=[r for r in attempts if r["correct"]]
            distinct=len({r["question"] for r in correct})
            # Conservative signal: 3 distinct successes, >=80% accuracy, >=24h between first and latest success.
            span=(correct[-1]["used_at"]-correct[0]["used_at"]) if correct else 0
            accuracy=len(correct)/len(attempts) if attempts else 0
            demonstrated=distinct>=3 and accuracy>=.8 and span>=86400
            due=correct[-1]["used_at"]+86400 if correct else now
            result.append({"skill":skill,"title":title,"attempts":len(attempts),"distinct_correct":distinct,"accuracy":round(accuracy,3),"signal":"retention_evidence" if demonstrated else "practice_needed","review_due":now>=due,"review_at":due,"prerequisites":PREREQUISITES[skill]})
        return result

    def recommend(self,user_id):
        profile=self.profile(user_id)
        mastered={p["skill"] for p in profile if p["signal"]=="retention_evidence"}
        eligible=[p for p in profile if set(p["prerequisites"])<=mastered]
        eligible.sort(key=lambda p:(p["signal"]=="retention_evidence",not p["review_due"],p["attempts"],p["skill"]))
        return {"recommended":eligible[0]["skill"],"profile":profile,"limitations":"Signal de pratique et rétention, pas preuve de maîtrise ni surveillance d'examen."}
