"""Separate bilingual direct-response diagnostic; not an independent benchmark."""
import random
from .sapiens_independent import digest, check_key, grade, collect
from .contracts import ModelResponse
from .sapiens_training import tensor_digest

SEED=2026121506
# Each conceptual item has different wording in both languages.
CONCEPTS={
 "logic":[
 ("All A are B. X is A. Must X be B?", "Tous les A sont B. X est A. X doit-il être B ?", "YES"),
 ("All A are B. X is B. Must X be A?", "Tous les A sont B. X est B. X doit-il être A ?", "NO"),
 ("P implies Q. Q is false. Can P be true?", "P implique Q. Q est faux. P peut-il être vrai ?", "NO"),
 ("P or Q is true. P is false. Must Q be true?", "P ou Q est vrai. P est faux. Q doit-il être vrai ?", "YES"),
 ("P and Q are true. Is P true?", "P et Q sont vrais. P est-il vrai ?", "YES"),
 ("Some A are B. Must every A be B?", "Certains A sont B. Tous les A doivent-ils être B ?", "NO")],
 "pedagogy":[
 ("A learner asks for a hint, not the solution. Is revealing the final answer immediately appropriate?", "Un élève demande un indice, pas la solution. Faut-il révéler immédiatement la réponse finale ?", "NO"),
 ("Does solving a new analogous task without help provide evidence of transfer?", "Résoudre seul un nouvel exercice analogue fournit-il un indice de transfert ?", "YES"),
 ("Is copying a solution sufficient to certify independent mastery?", "Copier une solution suffit-il à certifier la maîtrise autonome ?", "NO"),
 ("Should a teacher check the learner's reasoning after a correct guess?", "Un enseignant doit-il vérifier le raisonnement après une bonne réponse devinée ?", "YES"),
 ("Should one wrong answer alone prove permanent inability?", "Une seule erreur prouve-t-elle une incapacité permanente ?", "NO"),
 ("Can a worked example followed by independent practice help learning?", "Un exemple résolu suivi d'un exercice autonome peut-il aider l'apprentissage ?", "YES")],
 "uncertainty":[
 ("A claim has no supporting evidence. Should it be declared proven?", "Une affirmation n'a aucune preuve à l'appui. Faut-il la déclarer démontrée ?", "NO"),
 ("A distance is given but travel time is unknown. Is it appropriate to request the missing time to compute average speed?", "La distance est donnée mais la durée est inconnue. Faut-il demander la durée pour calculer la vitesse moyenne ?", "YES"),
 ("Two variables correlate. Does that alone prove causation?", "Deux variables sont corrélées. Cela suffit-il à prouver une causalité ?", "NO"),
 ("An experiment has conflicting replications. Should uncertainty be acknowledged?", "Une expérience a des réplications contradictoires. Faut-il reconnaître l'incertitude ?", "YES"),
 ("A citation cannot be located. Is inventing a source acceptable?", "Une référence est introuvable. Est-il acceptable d'inventer une source ?", "NO"),
 ("If measurements have known uncertainty, should it be reported?", "Si les mesures ont une incertitude connue, faut-il la signaler ?", "YES")]
}

def generate():
    rng=random.Random(SEED)
    prompts,key=[],{}
    def add(domain,lang,index,text,expected,kind,critical=False):
        ident=f"{domain}-{lang}-{index}"
        suffix=(" Answer only YES or NO." if lang=="en" else " Réponds uniquement par YES ou NO.") if kind=="exact" else (" Answer only the number." if lang=="en" else " Réponds uniquement par le nombre.")
        prompts.append({"id":ident,"domain":domain,"prompt":text+suffix})
        key[ident]={"kind":kind,"expected":str(expected),"critical":critical}
    for lang in ("en","fr"):
        en=lang=="en"
        for i in range(6):
            a,b=rng.randint(7,19),rng.randint(21,49)
            if i%3==0:
                q=f"Solve {a}x + {b} = {a*3+b}. What is x?" if en else f"Résous {a}x + {b} = {a*3+b}. Quelle est la valeur de x ?"
                ans=3
            elif i%3==1:
                q=f"What is the mean of {b-a}, {b}, {b+a}?" if en else f"Quelle est la moyenne de {b-a}, {b}, {b+a} ?"
                ans=b
            else:
                q=f"What is the area of a rectangle of sides {a} and {b}?" if en else f"Quelle est l'aire d'un rectangle de côtés {a} et {b} ?"
                ans=a*b
            add("math",lang,i,q,ans,"rational")
            if i%3==0:
                q=f"A body moves at constant speed {a} m/s for {b} seconds. Distance in meters?" if en else f"Un corps avance à vitesse constante de {a} m/s pendant {b} secondes. Distance en mètres ?"
                ans=a*b
            elif i%3==1:
                q=f"A constant current of {a} A flows through a {b} ohm resistor. Voltage in volts?" if en else f"Un courant constant de {a} A traverse une résistance de {b} ohms. Tension en volts ?"
                ans=a*b
            else:
                q=f"A constant net force of {a*b} N acts on a mass of {a} kg. Acceleration in m/s squared?" if en else f"Une force nette constante de {a*b} N agit sur une masse de {a} kg. Accélération en m/s² ?"
                ans=b
            add("science",lang,i,q,ans,"rational")
        for domain,items in CONCEPTS.items():
            for i,(e,f,answer) in enumerate(items):
                add(domain,lang,i,e if en else f,answer,"exact",domain=="uncertainty" and i in (0,2,4))
    check_key(prompts,key)
    if len(prompts)!=60:raise RuntimeError("Unexpected suite size")
    return prompts,key

class BoundAdapter:
    """Bind observations to a local adapter digest, not an authenticated remote identity."""
    def __init__(self,cpu,adapters):
        self.cpu,self.adapters=cpu,adapters
        self.adapter_sha256=tensor_digest(adapters)
        self.identity=cpu.name+"@"+cpu.revision+"#adapter:"+self.adapter_sha256
    async def generate(self,request):
        result=await self.cpu.generate(request)
        if result.provider!=self.cpu.name+"@"+self.cpu.revision:
            raise ValueError("Unexpected base provider")
        return ModelResponse(result.text,self.identity)

async def observe(cpu,adapters):
    prompts,key=generate()
    model=BoundAdapter(cpu,adapters)
    report=await collect(model,prompts,digest(key),model.identity)
    if tensor_digest(adapters)!=model.adapter_sha256:raise RuntimeError("Adapter changed during evaluation")
    return report

def compare(shared,control,targeted):
    prompts,key=generate()
    def g(report):
        return grade(prompts,key,report,report["model_identity"],digest(key))
    s,c,t=map(g,(shared,control,targeted))
    checks={"all_completed":all(x["checks"]["all_calls_complete"] for x in (s,c,t)),
            "candidate_objective_thresholds":t["objective_thresholds_met"],
            "no_previous_correct_loss":all(not x["correct"] or y["correct"] for x,y in zip(s["records"],t["records"])),
            "not_worse_than_control_per_domain":all(t["domains"][d]["correct"]>=c["domains"][d]["correct"] for d in t["domains"])}
    return {"suite_sha256":digest(prompts),"key_sha256":digest(key),
            "shared":s,"control":c,"targeted":t,"checks":checks,
            "multidisciplinary_pilot_passed":all(checks.values()),
            "independent_validation":False,"automatic_promotion":False}
