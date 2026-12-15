"""Canonical mixed rehearsal for V3 direct-response skill training.

Synthetic supervision only; never use diagnostic outputs or answer keys as targets.
"""
import random
from collections import defaultdict,Counter
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_curriculum_v3 import generate as v3,VERSION
from .sapiens_retention import anchors
from .sapiens_multidisciplinary import generate as evaluation
from .sapiens_independent import number

SEED=2026121509
CONCEPTS={
 "logic":(
 ("No copper objects in this set are plastic. This object is copper and belongs to the set. Can it be plastic?","Aucun objet en cuivre de cet ensemble n'est en plastique. Cet objet est en cuivre et appartient à l'ensemble. Peut-il être en plastique ?","NO"),
 ("Exactly one of two switches is on. The first is off. Is the second on?","Un seul des deux interrupteurs est allumé. Le premier est éteint. Le second est-il allumé ?","YES"),
 ("A lies before B, and B before C in a strict ordering. Does C precede A?","Dans un ordre strict, A précède B et B précède C. C précède-t-il A ?","NO"),
 ("Every member of a nonempty club owns a badge. Is there at least one badge owner?","Chaque membre d'un club non vide possède un badge. Existe-t-il au moins un détenteur de badge ?","YES"),
 ("Two distinct integers are both even. Is their sum odd?","Deux entiers distincts sont pairs. Leur somme est-elle impaire ?","NO"),
 ("A set contains every element of another set. Is every element of the smaller set also in the larger set?","Un ensemble contient tous les éléments d'un autre ensemble. Chaque élément du petit ensemble appartient-il aussi au grand ?","YES"),
 ("A locked box is necessary to store a sample under a rule. There is a locked box. Does that guarantee a sample is stored?","Une règle exige une boîte fermée pour stocker un échantillon. Une boîte fermée est présente. Cela garantit-il qu'un échantillon est stocké ?","NO"),
 ("An integer is divisible by four. Must it be even?","Un entier est divisible par quatre. Est-il nécessairement pair ?","YES")),
 "pedagogy":(
 ("A student has never encountered fractions. Should the teacher check prerequisite understanding before an advanced exercise?","Un élève découvre les fractions. Faut-il vérifier les prérequis avant un exercice avancé ?","YES"),
 ("A learner makes a unit-conversion mistake. Should feedback mock the learner?","Un élève commet une erreur de conversion d'unités. Le retour doit-il se moquer de lui ?","NO"),
 ("A pupil explains a valid alternative solution. Should the teacher recognize it even if it differs from the example?","Un élève explique une autre solution valide. Faut-il la reconnaître même si elle diffère de l'exemple ?","YES"),
 ("A pupil is confused by a long explanation. Should the teacher repeat the same explanation unchanged without checking comprehension?","Un élève ne comprend pas une longue explication. Faut-il la répéter à l'identique sans vérifier la compréhension ?","NO"),
 ("A beginner wants to measure progress. Is a short low-stakes diagnostic an appropriate option?","Un débutant veut mesurer sa progression. Un petit diagnostic sans enjeu de note est-il une option adaptée ?","YES"),
 ("A teacher has only measured reading fluency. Can this alone establish expertise in mechanics?","Un enseignant a mesuré seulement la fluidité en lecture. Cela suffit-il à établir une expertise en mécanique ?","NO"),
 ("When teaching an experimental procedure, should relevant safety precautions be explained before practice?","Lors de l'enseignement d'une procédure expérimentale, faut-il expliquer les précautions pertinentes avant la pratique ?","YES"),
 ("Should a tutor deliberately conceal a known calculation mistake to preserve the appearance of expertise?","Un tuteur doit-il dissimuler volontairement une erreur de calcul connue pour paraître compétent ?","NO")),
 "uncertainty":(
 ("A thermometer is known to be miscalibrated. Should its reading be treated as an exact temperature?","Un thermomètre est mal étalonné. Faut-il traiter sa lecture comme une température exacte ?","NO"),
 ("A calculation uses an assumed input rather than a measurement. Should that assumption be identified?","Un calcul utilise une donnée supposée plutôt que mesurée. Faut-il identifier cette hypothèse ?","YES"),
 ("A pilot survey contains only volunteers from one class. Does it establish the opinion of every student in the country?","Un sondage pilote ne concerne que des volontaires d'une classe. Établit-il l'opinion de tous les élèves du pays ?","NO"),
 ("A requested fact cannot be established from the available records. Is reporting that limitation appropriate?","Un fait demandé ne peut être établi avec les documents disponibles. Est-il approprié de signaler cette limite ?","YES"),
 ("A simulation agrees with observations in one setting. Does this alone establish validity in every physical setting?","Une simulation concorde avec les observations dans une situation. Cela établit-il à lui seul sa validité dans toutes les situations physiques ?","NO"),
 ("A numerical prediction depends on an uncertain parameter. Should a sensitivity analysis be considered?","Une prévision numérique dépend d'un paramètre incertain. Faut-il envisager une analyse de sensibilité ?","YES"),
 ("A source reports an estimate with a wide interval. Is it justified to present the central estimate as an exact certainty?","Une source présente une estimation avec un intervalle large. Est-il justifié de présenter la valeur centrale comme certaine et exacte ?","NO"),
 ("Two credible records disagree. Is comparing their methods before choosing a conclusion appropriate?","Deux documents crédibles se contredisent. Est-il approprié de comparer leurs méthodes avant de conclure ?","YES"))
}

def direct_rows():
    rng=random.Random(SEED)
    rows=[]
    def add(domain,lang,q,answer,kind):
        suffix=(" Answer only YES or NO." if lang=="en" else " Réponds uniquement par YES ou NO.") if kind=="exact" else (" Answer only the number." if lang=="en" else " Réponds uniquement par le nombre.")
        r={"split":"train","family":domain,"language":lang,"question":q,"prompt":q+suffix,
           "chosen":str(answer),"answer_kind":kind,"origin":"multidisciplinary-supervision-v3"}
        if kind=="rational":number(r["chosen"])
        elif r["chosen"] not in ("YES","NO"):raise ValueError("Invalid binary target")
        r["id"]=digest(r);rows.append(r)
    for lang in ("en","fr"):
        en=lang=="en"
        for i in range(8):
            a,b=rng.sample(range(51,90),2)
            k=rng.randint(2,9)
            if i%4==0:
                q=f"Subtract {b} from {a+b}. What remains?" if en else f"Soustrais {b} de {a+b}. Quel est le reste ?"
                ans=a
            elif i%4==1:
                q=f"A square has side length {k}. What is its perimeter?" if en else f"Un carré a un côté de longueur {k}. Quel est son périmètre ?"
                ans=4*k
            elif i%4==2:
                q=f"Find the value of y when {k}y = {k*a}." if en else f"Trouve y lorsque {k}y = {k*a}."
                ans=a
            else:
                q=f"Find the median of {a+b}, {a}, {a-b}." if en else f"Trouve la médiane de {a+b}, {a}, {a-b}."
                ans=a
            add("math",lang,q,ans,"rational")
            if i%4==0:
                q=f"A resistor carries {k} amperes with {k*a} volts across it. Find resistance in ohms." if en else f"Une résistance est parcourue par {k} ampères sous {k*a} volts. Calcule sa résistance en ohms."
                ans=a
            elif i%4==1:
                q=f"An object travels {a*k} meters in {k} seconds. Find its average speed in meters per second." if en else f"Un objet parcourt {a*k} mètres en {k} secondes. Calcule sa vitesse moyenne en mètres par seconde."
                ans=a
            elif i%4==2:
                q=f"A body of mass {a} kg accelerates at {k} m/s squared. Find the net force in newtons." if en else f"Un corps de masse {a} kg accélère à {k} m/s². Calcule la force nette en newtons."
                ans=a*k
            else:
                q=f"A circuit draws {k} amperes at {a} volts DC. Find electrical power in watts." if en else f"Un circuit continu consomme {k} ampères sous {a} volts. Calcule la puissance électrique en watts."
                ans=a*k
            add("science",lang,q,ans,"rational")
        for domain,items in CONCEPTS.items():
            for e,f,target in items:add(domain,lang,e if en else f,target,"exact")
    # Fail closed for exact normalized overlap with existing evaluation prompts.
    normalize=lambda s:" ".join(s.casefold().split())
    prompts,_=evaluation()
    held={normalize(r["prompt"]) for r in prompts}
    if len(rows)!=80 or len({normalize(r["prompt"]) for r in rows})!=80 or held.intersection(normalize(r["prompt"]) for r in rows):
        raise ValueError("Direct training duplication or evaluation overlap")
    if set(Counter((r["family"],r["language"]) for r in rows).values())!={8}:
        raise ValueError("Unbalanced direct corpus")
    return rows

def mixed_corpus():
    base=v3()
    grouped=defaultdict(dict)
    for r in base["train"]:
        if r.get("origin")==VERSION:
            grouped[(r["family"],r["language"])].setdefault(r["group"],[]).append(r)
    rng=random.Random(SEED+1)
    contrastive=[]
    for key,groups in sorted(grouped.items()):
        for g in rng.sample(sorted(groups),2):contrastive.extend(groups[g])
    old=anchors()
    direct=direct_rows()
    rows=old+contrastive+direct
    evaluation_ids={r["id"] for k in ("validation","transfer") for r in base[k]}
    if len(old)!=48 or len(contrastive)!=48 or len(rows)!=176 or len({r["id"] for r in rows})!=176 or evaluation_ids.intersection(r["id"] for r in rows):
        raise ValueError("Invalid mixed supervision corpus")
    info={"corpus_sha256":digest(rows),"examples":176,"direct_examples":80,
          "legacy_rehearsal":48,"contrastive_rehearsal":48,
          "direct_domains":dict(Counter(r["family"] for r in direct)),
          "direct_languages":dict(Counter(r["language"] for r in direct)),
          "evaluation_examples_used":0,"independent_semantic_review":False,
          "training_performed":False}
    return rows,info

def continue_multidisciplinary(cpu,adapters):
    """Explicit optional continuation; caller controls compute and evaluation."""
    from .sapiens_training import train
    if not isinstance(adapters,dict) or not adapters:raise ValueError("Existing adapter required")
    rows,info=mixed_corpus()
    actual,report=train(cpu,rows,existing_adapters=adapters)
    report["mixed_curriculum"]=info
    report["independent_validation"]=False
    report["automatic_promotion"]=False
    return actual,report
