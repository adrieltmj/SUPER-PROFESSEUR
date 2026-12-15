"""Bounded Socratic project sequences with separate unaided transfer checks."""
from fractions import Fraction as F
import json
import secrets
import time
from .science import canonical,digest
from .math_tools import rational

VERSION="athena-project-v1"
PROJECTS={"journey":"Comparer les vitesses","circuit":"Comprendre un circuit idéal","measurement":"Analyser des mesures"}
DAY=86400

def stage(question,expected,hint,method):
    return {"question":question,"expected":str(F(expected)),"hint":hint,"method":method}

def project(kind,a,b,c):
    if kind=="journey":
        stages=[
            stage(f"Un mobile parcourt {a*b} m en {b} s. Quelle est sa vitesse moyenne en m/s ?",a,"Quelle relation lie distance et durée ?","Diviser la distance par le temps."),
            stage(f"Il parcourt ensuite {2*a*c} m en {c} s. Quelle est la vitesse sur ce deuxième trajet en m/s ?",2*a,"Utilise seulement les données du deuxième trajet.","Calculer la deuxième distance divisée par sa durée."),
            stage(f"Pour ces deux trajets, quelle est la vitesse moyenne globale en m/s ?",F(a*b+2*a*c,b+c),"Les deux trajets ont-ils nécessairement la même durée ?","Diviser la somme des distances par la somme des durées, pas simplement moyenner les vitesses.")]
        transfer=stage(f"Un coureur parcourt {a} m à {b} m/s, puis {a} m à {c} m/s. Quelle est sa vitesse moyenne totale en m/s ?",F(2*b*c,b+c),"","Calculer les deux durées par distance/vitesse, puis diviser la distance totale par la durée totale.")
    elif kind=="circuit":
        stages=[
            stage(f"Deux résistances idéales de {a} et {b} ohms sont en série. Donne la résistance totale en ohms.",a+b,"Comment les résistances en série se combinent-elles ?","Additionner les résistances."),
            stage(f"Une tension de {c*(a+b)} V est appliquée au circuit précédent. Donne le courant en A.",c,"Quelle est la relation entre tension, résistance et courant ?","Diviser la tension totale par la résistance totale."),
            stage(f"Quelle est la puissance totale dissipée en W par le circuit précédent ?",c*c*(a+b),"La puissance dépend de la tension et du courant.","Multiplier tension et courant.")]
        transfer=stage(f"Deux résistances idéales de {a} et {b} ohms sont en parallèle sous {c} V. Donne le courant total en A.",F(c,a)+F(c,b),"","Calculer les courants des deux branches puis les additionner.")
    elif kind=="measurement":
        stages=[
            stage(f"Trois mesures valent {a}, {a+b} et {a+b+c} cm. Donne leur moyenne en cm.",F(3*a+2*b+c,3),"Comment calculer une moyenne de trois valeurs ?","Additionner les trois mesures et diviser par trois."),
            stage(f"Pour les trois mesures précédentes, donne leur étendue en cm.",b+c,"Identifie les valeurs extrêmes.","Soustraire la plus petite valeur de la plus grande."),
            stage(f"On ajoute {c} cm à chacune des trois mesures. De combien leur moyenne augmente-t-elle en cm ?",c,"Que devient la somme quand chaque valeur augmente du même nombre ?","La somme augmente de trois fois le décalage ; la moyenne augmente du décalage.")]
        transfer=stage(f"Un groupe de {a} mesures a une moyenne de {b} cm ; un groupe de {c} mesures a une moyenne de {b+2} cm. Donne la moyenne globale en cm.",F(a*b+c*(b+2),a+c),"","Pondérer chaque moyenne par son effectif puis diviser par l'effectif total.")
    else:raise ValueError("Unknown project")
    return stages,transfer

def equal(response,expected):
    try:return rational(response.strip().replace(",","."))==rational(expected)
    except (ValueError,AttributeError):return False

class Socratic:
    def __init__(self,store,clock=time.time,draw=secrets.randbelow):
        self.store,self.clock,self.draw=store,clock,draw
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS athena_projects (id TEXT PRIMARY KEY, owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, payload TEXT NOT NULL, checksum TEXT NOT NULL, created INTEGER NOT NULL, progress TEXT NOT NULL)")
    def _read(self,db,owner,ident):
        row=db.execute("SELECT * FROM athena_projects WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if row is None:raise LookupError("Project unavailable")
        data=json.loads(row["payload"])
        if digest(data)!=row["checksum"] or data["version"]!=VERSION:
            raise RuntimeError("Project integrity mismatch")
        return data,json.loads(row["progress"])
    def _save(self,db,owner,ident,progress):
        db.execute("UPDATE athena_projects SET progress=? WHERE owner=? AND id=?",(canonical(progress),owner,ident))
    def view(self,data,p,now):
        index=p["index"]
        if index<3:
            return {"id":data["id"],"project":data["kind"],"phase":"guided","step":index+1,
                    "question":data["stages"][index]["question"],"attempts":p["attempts"],"hint_used":p["hint_used"]}
        if index==3:
            return {"id":data["id"],"project":data["kind"],"phase":"transfer" if now>=p["transfer_at"] else "review_wait",
                    "available_at":p["transfer_at"],"question":data["transfer"]["question"] if now>=p["transfer_at"] else None}
        return {"id":data["id"],"project":data["kind"],"phase":"completed",
                "guided_first_try_without_hint":sum(x["first_try_without_hint"] for x in p["guided"]),
                "transfer_correct":p["transfer_correct"],"mastery_certified":False,"external_assistance_monitored":False}
    def start(self,owner,kind):
        if kind not in PROJECTS:raise ValueError("Unknown project")
        a,b,c=(self.draw(30)+2 for _ in range(3))
        if b==c:c=2+(c-1)%30
        stages,transfer=project(kind,a,b,c)
        ident=secrets.token_urlsafe(24);now=int(self.clock())
        data={"id":ident,"kind":kind,"version":VERSION,"stages":stages,"transfer":transfer}
        p={"index":0,"attempts":0,"hint_used":False,"guided":[]}
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM athena_projects WHERE owner=?",(owner,)).fetchone()[0]>=50:
                raise ValueError("Project capacity reached")
            db.execute("INSERT INTO athena_projects VALUES(?,?,?,?,?,?)",(ident,owner,canonical(data),digest(data),now,canonical(p)))
        return self.view(data,p,now)
    def get(self,owner,ident):
        with self.store.connect() as db:data,p=self._read(db,owner,ident)
        return self.view(data,p,int(self.clock()))
    def hint(self,owner,ident):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data,p=self._read(db,owner,ident)
            if p["index"]>=3:raise ValueError("Hints unavailable in transfer")
            p["hint_used"]=True
            self._save(db,owner,ident,p)
            return {"hint":data["stages"][p["index"]]["hint"],"assisted":True}
    def answer(self,owner,ident,response):
        if not isinstance(response,str) or not 1<=len(response)<=64:raise ValueError("Invalid response")
        now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data,p=self._read(db,owner,ident)
            i=p["index"]
            if i>=4:raise ValueError("Project already completed")
            if i==3:
                if now<p["transfer_at"]:raise ValueError("Transfer not yet available")
                current=data["transfer"]
                p["transfer_correct"]=equal(response,current["expected"])
                p["index"]=4
                self._save(db,owner,ident,p)
                return {"correct":p["transfer_correct"],"method":current["method"],"expected":current["expected"],"next":self.view(data,p,now)}
            current=data["stages"][i]
            correct=equal(response,current["expected"])
            p["attempts"]+=1
            if not correct and p["attempts"]<3:
                self._save(db,owner,ident,p)
                return {"correct":False,"feedback":"Vérifie ton raisonnement ou demande un indice.","next":self.view(data,p,now)}
            p["guided"].append({"correct":correct,"first_try_without_hint":correct and p["attempts"]==1 and not p["hint_used"]})
            p.update(index=i+1,attempts=0,hint_used=False)
            if p["index"]==3:p["transfer_at"]=now+DAY
            self._save(db,owner,ident,p)
            return {"correct":correct,"method":current["method"],"expected":current["expected"],"next":self.view(data,p,now)}
    def clear(self,owner):
        with self.store.connect() as db:
            return db.execute("DELETE FROM athena_projects WHERE owner=?",(owner,)).rowcount
