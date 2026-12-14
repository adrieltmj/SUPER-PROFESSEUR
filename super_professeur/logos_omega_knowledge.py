"""OMEGA KNOWLEDGE: versioned concept graph and quarantined documentary claims.

Built-in rules have limited mathematical scope. External source metadata and
operator review are NOT proof of truth or reviewer identity. No document can
automatically enter neural training or trusted retrieval.
"""
import hashlib
import json
import re
import sqlite3
import unicodedata
from contextlib import closing
from urllib.parse import urlsplit

MAX_CLAIMS=10000
MAX_QUERY=256
CONCEPTS={
    "integer_arithmetic":("math",(), "Arithmétique entière","Integer arithmetic","Addition, soustraction et multiplication des entiers ; la division par un entier non nul peut donner un rationnel.","Integer addition, subtraction and multiplication; division by a nonzero integer may give a rational number."),
    "rational_number":("math",("integer_arithmetic",),"Nombre rationnel","Rational number","Fraction, numérateur, dénominateur non nul","Fraction numerator nonzero denominator"),
    "fraction_addition":("math",("rational_number",),"Addition de fractions","Fraction addition","a/b + c/d = (ad+bc)/(bd), b et d non nuls","a/b + c/d = (ad+bc)/(bd), b and d nonzero"),
    "linear_equation":("math",("integer_arithmetic","rational_number"),"Équation linéaire","Linear equation","ax+b=c implique x=(c-b)/a si a est non nul","ax+b=c implies x=(c-b)/a when a is nonzero"),
    "mean":("statistics",("rational_number",),"Moyenne arithmétique","Arithmetic mean","Pour une liste non vide, additionner toutes les valeurs puis diviser par leur nombre.","For a nonempty list, add every value and divide by the number of values."),
    "rectangle_area":("geometry",("integer_arithmetic",),"Aire du rectangle","Rectangle area","A = longueur × largeur, dimensions positives dans la même unité ; des mètres donnent des m².","A = length × width, positive dimensions in the same unit; metres give m²."),
    "physical_units":("physics",("rational_number",),"Unités physiques","Physical units","Convertir les grandeurs vers des unités cohérentes avant calcul","Convert quantities to consistent units before calculation"),
    "kinetic_energy":("physics",("physical_units","rational_number"),"Énergie cinétique classique","Classical kinetic energy","E=mv²/2 en mécanique non relativiste ; m en kg, v en m/s et E en J.","E=mv²/2 in nonrelativistic mechanics; m in kg, v in m/s and E in J."),
    "ohm_law":("electricity",("physical_units","integer_arithmetic"),"Loi d'Ohm","Ohm's law","U=RI pour un conducteur ohmique ; R en Ω, I en A, U en V, dans les conditions où R reste constante.","U=RI (also V=IR) for an ohmic conductor; R in Ω, I in A and voltage in V, under conditions where R is constant."),
}
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def graph():
    result={k:{"id":k,"domain":v[0],"prerequisites":list(v[1]),
               "fr":{"title":v[2],"rule":v[4]},"en":{"title":v[3],"rule":v[5]},
               "source":"repository-authored scoped foundational rule","external_validation":False}
            for k,v in CONCEPTS.items()}
    for k in result:
        learning_path(k,result)
    return result

def learning_path(concept,nodes=None):
    if nodes is None:
        nodes=graph()
    if concept not in nodes:
        raise ValueError("Unknown concept")
    visiting=set();done=set();order=[]
    def visit(k):
        if k not in nodes or k in visiting:
            raise ValueError("Invalid prerequisite graph")
        if k in done:
            return
        visiting.add(k)
        for p in nodes[k]["prerequisites"]:
            visit(p)
        visiting.remove(k);done.add(k);order.append(k)
    visit(concept)
    return order

def words(text):
    text=unicodedata.normalize("NFKD",text.casefold())
    return set(re.findall(r"\w+","".join(c for c in text if not unicodedata.combining(c))))

def retrieve(query,language="fr",limit=5):
    if type(query) is not str or not 1<=len(query)<=MAX_QUERY or language not in ("fr","en") or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid search")
    terms=words(query);matches=[]
    for k,node in graph().items():
        body=node[language]
        score=len(terms&words(body["title"]+" "+body["rule"]+" "+k.replace("_"," ")))
        if score:
            matches.append((score,k,node))
    return [{"score":s,"concept":n,"learning_path":learning_path(k),"training_eligible":False}
            for s,k,n in sorted(matches,key=lambda x:(-x[0],x[1]))[:limit]]

def bounded(value,n):
    if type(value) is not str or not value.strip() or len(value.encode("utf-8"))>n:
        raise ValueError("Invalid text")
    return value.strip()

def normalize_claim(claim):
    if type(claim) is not dict or set(claim)!={"concept","statement","language","source_url","excerpt","source_sha256","claim_key"}:
        raise ValueError("Invalid claim schema")
    c={k:bounded(v,8192 if k=="excerpt" else 2048) for k,v in claim.items()}
    if c["concept"] not in CONCEPTS or c["language"] not in ("fr","en"):
        raise ValueError("Unknown concept or language")
    u=urlsplit(c["source_url"])
    if u.scheme!="https" or not u.hostname or u.username or u.password:
        raise ValueError("HTTPS source locator required")
    if not re.fullmatch("[a-z0-9_.-]{1,100}",c["claim_key"]):
        raise ValueError("Invalid claim key")
    if hashlib.sha256(c["excerpt"].encode()).hexdigest()!=c["source_sha256"]:
        raise ValueError("Excerpt digest mismatch")
    return c

class Knowledge:
    def __init__(self,path):
        self.path=str(path)
        if self.path==":memory:":
            raise ValueError("Persistent ledger required")
        with closing(self.connect()) as db,db:
            db.execute("""CREATE TABLE IF NOT EXISTS omega_claims(
                id TEXT PRIMARY KEY, body TEXT NOT NULL, previous TEXT,
                review TEXT, FOREIGN KEY(previous) REFERENCES omega_claims(id))""")
    def connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def _checked(self,row):
        body=normalize_claim(json.loads(row["body"]))
        if digest({"claim":body,"previous":row["previous"]})!=row["id"]:
            raise ValueError("Claim integrity failure")
        review=json.loads(row["review"]) if row["review"] else None
        return {"id":row["id"],"claim":body,"previous":row["previous"],"review":review,
                "status":"operator_reviewed" if review else "quarantined",
                "training_eligible":False,"trusted_retrieval":False}
    def submit(self,claim,previous=None):
        body=normalize_claim(claim)
        key=digest({"claim":body,"previous":previous})
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            existing=db.execute("SELECT * FROM omega_claims WHERE id=?",(key,)).fetchone()
            if existing:
                return self._checked(existing)
            if db.execute("SELECT count(*) FROM omega_claims").fetchone()[0]>=MAX_CLAIMS:
                raise ValueError("Claim ledger capacity")
            if previous is not None:
                old=db.execute("SELECT * FROM omega_claims WHERE id=?",(previous,)).fetchone()
                if old is None:
                    raise ValueError("Missing prior revision")
                prior=self._checked(old)["claim"]
                if any(prior[k]!=body[k] for k in ("concept","claim_key","language","source_url")):
                    raise ValueError("Revision identity mismatch")
            db.execute("INSERT INTO omega_claims(id,body,previous) VALUES(?,?,?)",
                       (key,json.dumps(body,ensure_ascii=False,sort_keys=True),previous))
            return self._checked(db.execute("SELECT * FROM omega_claims WHERE id=?",(key,)).fetchone())
    def review(self,id,*,operator,notes):
        """Record local operator attestation, not independently authenticated."""
        attestation={"operator":bounded(operator,128),"notes":bounded(notes,2048),
                     "independent_verification":False}
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT * FROM omega_claims WHERE id=?",(id,)).fetchone()
            if row is None:
                raise ValueError("Unknown claim")
            self._checked(row)
            if row["review"]:
                raise ValueError("Review already recorded; submit a new revision")
            db.execute("UPDATE omega_claims SET review=? WHERE id=?",(json.dumps(attestation,sort_keys=True),id))
            return self._checked(db.execute("SELECT * FROM omega_claims WHERE id=?",(id,)).fetchone())
    def inspect(self,concept,claim_key,language="fr"):
        if concept not in CONCEPTS or language not in ("fr","en"):
            raise ValueError("Invalid concept")
        bounded(claim_key,100)
        with closing(self.connect()) as db:
            rows=[self._checked(r) for r in db.execute("SELECT * FROM omega_claims ORDER BY id LIMIT ?",(MAX_CLAIMS+1,))]
        if len(rows)>MAX_CLAIMS:
            raise ValueError("Claim ledger capacity")
        group=[r for r in rows if all(r["claim"][k]==v for k,v in (("concept",concept),("claim_key",claim_key),("language",language)))]
        reviewed=[r for r in group if r["review"]]
        superseded={r["previous"] for r in reviewed}
        active=[r for r in reviewed if r["id"] not in superseded]
        # Literal disagreement is flagged for adjudication, not semantic proof.
        variants={unicodedata.normalize("NFKC",r["claim"]["statement"]).strip() for r in active}
        return {"claims":group,"active_reviewed":active,
                "possible_conflict":len(variants)>1,
                "trusted_retrieval":False,"training_eligible":False}
