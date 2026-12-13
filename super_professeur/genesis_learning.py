"""GENESIS X: authenticated, bounded research-method practice.

One attempt per stage; correction revealed only after submission.
Practice evidence is not proof of unaided work or scientific mastery.
"""
from fractions import Fraction
import json
import secrets
import time
from .math_tools import rational
from .science import canonical,digest

VERSION="genesis-research-practice-v1"
TTL=3600
MAX_ACTIVE=3
MAX_HISTORY=200
STAGES=("induction","refutation","transfer")

class ResearchPracticeError(ValueError):
    pass

def generate(draw=secrets.randbelow):
    # Independent coefficients for the transfer task; never repeat the first law.
    a=draw(7)+2;b=draw(9)+1
    c=a+draw(5)+1;d=draw(9)+1
    # The two laws have distinct coefficients, and test inputs are absent from examples.
    first={"stage":"induction","question":"Les observations suivent une relation affine y = ax + b. Retrouve a et b, puis prédis y pour x = 5.",
           "observations":[{"x":str(x),"y":str(a*x+b)} for x in (0,1,3)],
           "fields":["a","b","prediction"],"prediction_x":"5"}
    second={"stage":"refutation","question":"Un chercheur affirme que x² - k est toujours positif ou nul sur [-4,4]. Donne une valeur rationnelle de x qui réfute l'affirmation, puis calcule x² - k.",
            "k":str(draw(8)+1),"domain":["-4","4"],"fields":["x","value"]}
    third={"stage":"transfer","question":"Deux nouvelles observations suivent une relation affine. Retrouve les coefficients, prédis la valeur au point réservé et indique si la mesure indépendante proposée est compatible avec une erreur absolue maximale de 1.",
           "observations":[{"x":str(x),"y":str(c*x+d)} for x in (2,4)],
           "prediction_x":"7","measurement":str(7*c+d+(2 if draw(2) else -1)),
           "absolute_tolerance":"1","fields":["a","b","prediction","compatible"]}
    answers=[{"a":str(a),"b":str(b),"prediction":str(5*a+b)},{"k":second["k"]},
             {"a":str(c),"b":str(d),"prediction":str(7*c+d),
              "compatible":abs(int(third["measurement"])-(7*c+d))<=1}]
    return {"version":VERSION,"questions":[first,second,third],"answers":answers}

def bounded(value):
    try:v=rational(value)
    except ValueError as exc:raise ResearchPracticeError("Use a rational number") from exc
    if abs(v.numerator)>10**6 or v.denominator>10**6:
        raise ResearchPracticeError("Number outside practice bounds")
    return v

def assess(task,index,response):
    question=task["questions"][index]
    answer=task["answers"][index]
    if not isinstance(response,dict) or set(response)!=set(question["fields"]):
        raise ResearchPracticeError("Supply exactly the requested fields")
    if index==1:
        x=bounded(response["x"]);v=bounded(response["value"]);k=bounded(answer["k"])
        inside=-4<=x<=4
        computed=x*x-k
        checks={"inside_domain":inside,"substitution_correct":v==computed,"refutes_claim":computed<0}
        correction={"example_x":"0","value":str(-k),
                    "method":"Vérifie l'appartenance au domaine, remplace x dans x²-k et cherche une valeur strictement négative."}
    else:
        values={key:bounded(response[key]) for key in ("a","b","prediction")}
        checks={key:values[key]==bounded(answer[key]) for key in values}
        if index==2:
            if type(response["compatible"]) is not bool:raise ResearchPracticeError("compatible must be Boolean")
            checks["compatible"]=response["compatible"]==answer["compatible"]
        correction={**answer,"method":"Calcule a = (y₂-y₁)/(x₂-x₁), puis b = y₁-a*x₁. Vérifie les observations avant de prédire au point réservé."}
        if index==2:correction["method"]+=" Compare ensuite l'écart absolu entre mesure et prédiction à la tolérance déclarée."
    return {"stage":question["stage"],"checks":checks,"correct":all(checks.values()),"correction":correction,
            "mastery_verified":False}

class ResearchPractice:
    def __init__(self,store,clock=time.time,draw=secrets.randbelow):
        self.store,self.clock,self.draw=store,clock,draw

    def initialize(self):
        with self.store.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS genesis_practice (
                id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                payload TEXT NOT NULL,sha256 TEXT NOT NULL,created_at INTEGER NOT NULL,expires_at INTEGER NOT NULL,
                stage INTEGER NOT NULL CHECK(stage BETWEEN 0 AND 3),
                results TEXT NOT NULL,results_sha256 TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS genesis_practice_owner ON genesis_practice(user_id,expires_at,stage)")

    def issue(self,user_id):
        now=int(self.clock());ident=secrets.token_urlsafe(24)
        task=generate(self.draw)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            active=db.execute("SELECT count(*) FROM genesis_practice WHERE user_id=? AND stage<3 AND expires_at>?",(user_id,now)).fetchone()[0]
            if active>=MAX_ACTIVE:raise ResearchPracticeError("Too many active research exercises")
            count=db.execute("SELECT count(*) FROM genesis_practice WHERE user_id=?",(user_id,)).fetchone()[0]
            if count>=MAX_HISTORY:
                # Do not silently discard completed evidence or expire another user's work.
                raise ResearchPracticeError("Research exercise history capacity reached")
            db.execute("INSERT INTO genesis_practice VALUES(?,?,?,?,?,?,?,?,?)",
                       (ident,user_id,canonical(task),digest(task),now,now+TTL,0,canonical([]),digest([])))
        return {"id":ident,"question":task["questions"][0],"expires_in":TTL,"stage_number":1,
                "total_stages":3,"mode":"research_method_practice","mastery_verified":False}

    def _load(self,db,user_id,ident):
        row=db.execute("SELECT * FROM genesis_practice WHERE id=? AND user_id=?",(ident,user_id)).fetchone()
        if row is None:raise LookupError("Research exercise unavailable")
        task=json.loads(row["payload"]);results=json.loads(row["results"])
        if digest(task)!=row["sha256"] or digest(results)!=row["results_sha256"] or len(results)!=row["stage"] or task.get("version")!=VERSION:
            raise RuntimeError("Research exercise integrity mismatch")
        return row,task,results

    def submit(self,user_id,ident,stage,response):
        if type(stage) is not int or not 1<=stage<=3:raise ResearchPracticeError("Invalid stage")
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row,task,results=self._load(db,user_id,ident)
            if row["expires_at"]<=now or row["stage"]>=3 or stage!=row["stage"]+1:
                raise ResearchPracticeError("Expired, completed or out-of-order stage")
            feedback=assess(task,row["stage"],response)
            results.append({"stage":feedback["stage"],"correct":feedback["correct"],"checks":feedback["checks"]})
            next_index=stage
            db.execute("UPDATE genesis_practice SET stage=?,results=?,results_sha256=? WHERE id=? AND user_id=?",
                       (next_index,canonical(results),digest(results),ident,user_id))
        complete=next_index==3
        return {"id":ident,"feedback":feedback,"completed":complete,"next_stage":None if complete else next_index+1,
                "next_question":None if complete else task["questions"][next_index],
                "practice_evidence":results,"mastery_verified":False,"unaided_work_verified":False,
                "scientific_discovery_verified":False}

    def progress(self,user_id,ident):
        with self.store.connect() as db:
            row,task,results=self._load(db,user_id,ident)
        expired=row["expires_at"]<=int(self.clock())
        active=not expired and row["stage"]<3
        return {"id":ident,"completed":row["stage"]==3,"expired":expired,
                "next_stage":row["stage"]+1 if active else None,
                "next_question":task["questions"][row["stage"]] if active else None,
                "practice_evidence":results,"stages_completed":row["stage"],"mastery_verified":False,
                "unaided_work_verified":False,"retention_verified":False}

    def active(self,user_id):
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN")
            rows=db.execute("SELECT id FROM genesis_practice WHERE user_id=? AND stage<3 AND expires_at>? ORDER BY created_at DESC,id LIMIT ?",(user_id,now,MAX_ACTIVE)).fetchall()
            sessions=[]
            for r in rows:
                row,_,_=self._load(db,user_id,r["id"])
                sessions.append({"id":row["id"],"stages_completed":row["stage"],
                                 "expires_in":max(0,row["expires_at"]-now)})
        return {"sessions":sessions,"mastery_verified":False}
