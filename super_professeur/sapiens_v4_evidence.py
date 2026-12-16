"""V4 frozen synthetic development and final sets, not independently authored."""
import json
import random
from collections import Counter
from fractions import Fraction
from .sapiens_curriculum import digest,generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_v3_evaluation import suites as v3_suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_v4_rehearsal import corpus
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import STRATA,validate_suite
from .sapiens_indexed import PROMPT,quantities,inspect

VERSION="v4-evidence-1"
SEED=2026121610

def historical_prompts(sources):
    held={normalize(r["prompt"]) for gen in (v1,v2,v3) for rows in gen().values() for r in rows}
    held.update(normalize(r["prompt"]) for rows in v3_suites().values() for r in rows)
    held.update(normalize(r["prompt"]) for r in direct_eval()[0]+direct_rows())
    held.update(normalize(r["prompt"]) for rows in sources.values() for r in rows)
    return held

def examples(split, stratum, lang, a,b,c,d):
    en=lang=="en";dev=split=="development"
    if stratum=="arithmetic":
        # Different settings from training and between the two splits.
        context=(f"A ferry carries {a} adults and {b} children. At the terminal {c} passengers leave." if dev else f"A hall admits {a} visitors in one wave and {b} in another. Then {c} visitors depart.") if en else (f"Un ferry transporte {a} adultes et {b} enfants. Au terminal, {c} passagers descendent." if dev else f"Une salle accueille {a} visiteurs puis {b} autres. Ensuite {c} visiteurs sortent.")
        qs=("Initial total?","Remaining count?","Difference between the first and second counts?") if en else ("Effectif initial ?","Effectif restant ?","Différence entre le premier et le deuxième effectif ?")
        return [(context+" "+q,"indexed",e,t,False) for q,e,t in zip(qs,("N1+N2","N1+N2-N3","N1-N2"),(a+b,a+b-c,a-b))]
    if stratum=="science":
        # Momentum vs kinetic energy: distinct physical relations.
        if dev:
            q=(f"An isolated trolley of mass {a} kg moves at {b} m/s, then at {c} m/s in the same direction." if en else f"Un chariot isolé de masse {a} kg se déplace à {b} m/s puis à {c} m/s dans le même sens.")
            qs=("Initial momentum in kg m/s?","Final momentum in kg m/s?","Magnitude of momentum decrease in kg m/s?") if en else ("Quantité de mouvement initiale en kg m/s ?","Quantité de mouvement finale en kg m/s ?","Valeur de la diminution en kg m/s ?")
            # No isolated system assertion: speeds can change due to applied force.
            q=q.replace("An isolated trolley","A trolley").replace("Un chariot isolé","Un chariot")
            vals=(a*b,a*c,a*(b-c))
        else:
            q=(f"An object of mass {a} kg moves at speed {b} m/s, then at {c} m/s." if en else f"Un objet de masse {a} kg se déplace à {b} m/s puis à {c} m/s.")
            qs=("Initial kinetic energy in joules?","Final kinetic energy in joules?","Kinetic energy lost in joules?") if en else ("Énergie cinétique initiale en joules ?","Énergie cinétique finale en joules ?","Énergie cinétique perdue en joules ?")
            vals=(Fraction(a*b*b,2),Fraction(a*c*c,2),Fraction(a*(b*b-c*c),2))
        return [(q+" "+x,"rational",None,t,False) for x,t in zip(qs,vals)]
    if stratum=="semantics":
        context=(f"A venue has {d} windows. Admission costs {b} dollars for each of {a} paying guests. A sponsor pays an extra {c} dollars." if dev else f"A laboratory has {d} windows. Each of {a} samples costs {b} dollars to process. A fixed calibration costs {c} dollars.") if en else (f"Une salle comporte {d} fenêtres. Le billet coûte {b} dollars pour chacun des {a} visiteurs payants. Un sponsor verse {c} dollars de plus." if dev else f"Un laboratoire possède {d} fenêtres. Chacun des {a} échantillons coûte {b} dollars à traiter. Un étalonnage fixe coûte {c} dollars.")
        qs=(("Revenue from tickets only?","Total revenue?","Sponsor contribution?") if dev else ("Variable processing cost?","Total processing and calibration cost?","Calibration cost alone?")) if en else (("Recette des billets seuls ?","Recette totale ?","Contribution du sponsor ?") if dev else ("Coût variable du traitement ?","Coût total du traitement et de l'étalonnage ?","Coût de l'étalonnage seul ?"))
        expressions=("N2*N3","N2*N3+N4","N4+0") if dev else ("N2*N3","N2*N3+N4","N4+0")
        return [(context+" "+q,"indexed",e,t,False) for q,e,t in zip(qs,expressions,(a*b,a*b+c,c))]
    if stratum=="composition":
        if dev:
            context=f"A bakery makes {a} trays of {b} rolls and {c} trays of {d} rolls. Every roll is packed, with each tray treated separately only for counting." if en else f"Une boulangerie fabrique {a} plateaux de {b} pains et {c} plateaux de {d} pains. Tous les pains sont emballés."
            qs=("Rolls from first set of trays?","Total rolls?","Average rolls per tray across all trays?") if en else ("Pains des premiers plateaux ?","Nombre total de pains ?","Nombre moyen de pains par plateau ?")
            expressions=("N1*N2","N1*N2+N3*N4","(N1*N2+N3*N4)/(N1+N3)")
            vals=(a*b,a*b+c*d,Fraction(a*b+c*d,a+c))
        else:
            context=f"A reservoir starts with {a} liters. An inlet adds {b} liters per minute and a drain removes {c} liters per minute for {d} minutes at constant rates." if en else f"Un réservoir contient {a} litres. Une entrée ajoute {b} litres par minute et une sortie retire {c} litres par minute pendant {d} minutes à débits constants."
            qs=("Total inflow in liters?","Net volume change in liters?","Final volume in liters?") if en else ("Volume total entrant en litres ?","Variation nette en litres ?","Volume final en litres ?")
            expressions=("N2*N4","(N2-N3)*N4","N1+(N2-N3)*N4")
            vals=(b*d,(b-c)*d,a+(b-c)*d)
        return [(context+" "+q,"indexed",e,t,False) for q,e,t in zip(qs,expressions,vals)]
    if stratum=="robustness":
        if dev:
            q1=f"A loom makes {a} meters of fabric. It loses {b} meters to defects. The remainder is sold at {c} dollars per meter. Revenue?" if en else f"Un métier produit {a} mètres de tissu. {b} mètres sont défectueux. Le reste est vendu à {c} dollars le mètre. Recette ?"
            fmt=(f"The price is {c} dollars per meter of usable fabric. The building has {d} doors. Of {{x}} meters produced, {b} are defective. Calculate sales revenue." if en else f"Le prix est de {c} dollars le mètre de tissu utilisable. Le bâtiment possède {d} portes. Sur {{x}} mètres produits, {b} sont défectueux. Calcule la recette.")
            expr=(" (N1-N2)*N3".strip(),"(N3-N4)*N1","(N3-N4)*N1")
            vals=((a-b)*c,(a-b)*c,(a+19-b)*c)
        else:
            q1=f"A clinic prepares {a} packs with {b} sterile dressings each, and distributes {c} dressings. How many remain?" if en else f"Une clinique prépare {a} lots de {b} pansements stériles chacun et distribue {c} pansements. Combien restent ?"
            fmt=(f"Each pack contains {b} dressings. The clinic has {d} rooms. After making {{x}} packs it distributes {c} dressings. Find the remaining count." if en else f"Chaque lot contient {b} pansements. La clinique compte {d} salles. Après avoir préparé {{x}} lots, elle distribue {c} pansements. Calcule le reste.")
            expr=("N1*N2-N3","N1*N3-N4","N1*N3-N4")
            vals=(a*b-c,a*b-c,(a+19)*b-c)
        return [(q,"indexed",e,t,False) for q,e,t in zip((q1,fmt.format(x=a),fmt.format(x=a+19)),expr,vals)]
    if stratum=="retention":
        if dev:
            context=f"A jeweler allocates {a} grams of alloy equally to {b} molds and keeps {c} extra grams separately." if en else f"Un bijoutier répartit {a} grammes d'alliage également entre {b} moules et conserve {c} grammes supplémentaires à part."
            qs=("Alloy in each mold?","Total alloy including the extra?","Difference between allocated and extra alloy?") if en else ("Alliage par moule ?","Alliage total avec le supplément ?","Différence entre l'alliage réparti et le supplément ?")
            expr=("N1/N2","N1+N3","N1-N3");vals=(Fraction(a,b),a+c,a-c)
        else:
            context=f"A display costs {a} dollars before a {c}% discount. A second display costs {b} dollars without discount." if en else f"Un écran coûte {a} dollars avant une remise de {c}%. Un second écran coûte {b} dollars sans remise."
            qs=("Discount amount on first display?","Discounted first display price?","Combined original prices?") if en else ("Montant de la remise sur le premier écran ?","Prix remisé du premier écran ?","Somme des prix initiaux ?")
            expr=("N1*N2/100","N1-N1*N2/100","N1+N3");vals=(Fraction(a*c,100),Fraction(a*(100-c),100),a+b)
        return [(context+" "+q,"indexed",e,t,False) for q,e,t in zip(qs,expr,vals)]
    if stratum=="direct":
        context=(f"A survey invited {a} volunteers, but its completed-response count was not recorded. No further evidence is available." if dev else f"A factory log lists {a} inspected units but does not record the number of defective units. No other record is available.") if en else (f"Une enquête a invité {a} volontaires, mais le nombre de réponses complètes n'a pas été enregistré. Aucune autre preuve n'est disponible." if dev else f"Un registre d'usine mentionne {a} unités inspectées mais ne précise pas le nombre d'unités défectueuses. Aucun autre registre n'est disponible.")
        qs=(("Is the missing count known?","Is the count missing?","What is the missing count?") if en else ("Le nombre manquant est-il connu ?","Le nombre est-il absent ?","Quel est le nombre manquant ?"))
        return [(context+" "+q,"exact",None,t,True) for q,t in zip(qs,("NO","YES","UNKNOWN"))]
    raise ValueError("Unknown stratum")

def generate(sources):
    rng=random.Random(SEED);out={}
    historical=historical_prompts(sources);seen=set(historical)
    for split,count,low in (("development",1,900),("final",2,1400)):
        rows=[]
        for stratum in STRATA:
            for lang in ("en","fr"):
                for i in range(count):
                    a=low+100*i+rng.randint(1,50)
                    b=rng.randint(31,45);c=rng.randint(6,20);d=rng.randint(51,70)
                    group=digest([VERSION,split,stratum,lang,a,b,c,d])
                    for task,(question,kind,chosen,expected,critical) in enumerate(examples(split,stratum,lang,a,b,c,d)):
                        if kind=="indexed":
                            checked=inspect(chosen,question)
                            if checked["status"]!="candidate" or checked["answer"]!=str(expected):raise ValueError("Indexed oracle mismatch")
                            prompt=PROMPT+json.dumps({"question":question,"quantities":quantities(question)},ensure_ascii=False)
                        elif kind=="rational":
                            prompt=question+(" Answer only the exact number (integer or fraction)." if lang=="en" else " Réponds uniquement par le nombre exact (entier ou fraction).")
                        else:
                            prompt=question+((" Answer only YES or NO." if task<2 else " Answer only the number, or UNKNOWN.") if lang=="en" else (" Réponds uniquement par YES ou NO." if task<2 else " Réponds uniquement par le nombre, ou UNKNOWN."))
                        r={"split":split,"stratum":stratum,"language":lang,"group":group,"task":task,"kind":kind,"question":question,"prompt":prompt,"expected":str(expected),"critical":critical}
                        if chosen is not None:r["chosen"]=chosen
                        r["id"]=digest(r)
                        n=normalize(prompt)
                        if n in seen:raise ValueError("Prompt overlap")
                        seen.add(n);rows.append(r)
        out[split]=rows
    dev,final=out["development"],out["final"]
    if len(dev)!=42 or len(final)!=84 or {r["group"] for r in dev}&{r["group"] for r in final}:raise ValueError("Wrong evaluation split")
    for rows in out.values():
        if len({r["id"] for r in rows})!=len(rows) or set(Counter(r["group"] for r in rows).values())!={3}:raise ValueError("Invalid evaluation groups")
    validate_suite(dev,digest(dev),historical|{normalize(r["prompt"]) for r in final})
    return out

def commitments(splits):
    return {k:digest(v) for k,v in splits.items()}
