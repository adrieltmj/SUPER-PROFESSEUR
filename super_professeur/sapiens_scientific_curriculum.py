"""Preparation II: original synthetic, executable scientific tool-use curriculum.

No third-party text, historical answer keys, user records, or neural outputs.
Diagnostic candidate dataset only; training rights and external evaluation pending.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from collections import Counter
from hashlib import sha256
from .genesis_certificates import checksum,verify
from .science import calculate
from .sapiens_dimensions import calculate as dimensions
from .sapiens import ReasoningError
from .genesis_discovery import discover
from .genesis_falsification import find
from .genesis_optimization import optimize

VERSION="sapiens-scientific-tool-curriculum-v1"
FAMILIES={"train":("kinetic","ohm","speed","refutation","affine","missing_mass"),
          "validation":("acceleration","incompatible_units"),
          "transfer":("pendulum","minimum")}
COUNTS={"train":64,"validation":24,"transfer":24}
RIGHTS={"origin":"new_project_synthetic_templates","third_party_passages_imported":False,
        "owner_training_authorization":"pending","independent_review":"pending",
        "training_export_authorized":False}
FILES=("sapiens_scientific_curriculum.py","science.py","sapiens_dimensions.py","sapiens.py",
       "genesis_discovery.py","genesis_falsification.py","genesis_optimization.py",
       "genesis_certificates.py","math_tools.py","hybrid.py")
TOOLS=("science.calculate","dimensions.calculate","genesis.discover","genesis.find","genesis.optimize","abstain")

def strmap(**kwargs):
    return {k:str(v) for k,v in kwargs.items()}

def poly(*terms):
    return [{"powers":[p],"coefficient":str(c)} for p,c in terms]

def make_case(family,i,lang):
    n=i+1
    if family=="kinetic":
        m=n+1;v=2+n%7
        question=(f"Une masse ponctuelle classique de {m} kg se déplace à {v} m/s. Calcule son énergie cinétique en J.",
                  f"A classical point mass of {m} kg travels at {v} m/s. Calculate kinetic energy in J.")
        tool="science.calculate";args={"protocol":"kinetic-energy-v1","inputs":strmap(mass=m,velocity=v)}
        result=strmap(energy_J=Fraction(m*v*v,2))
    elif family=="ohm":
        i0=1+n%8;r=n+2
        question=(f"Une résistance idéale de {r} ohms est traversée par {i0} A. Calcule tension en V et puissance en W.",
                  f"An ideal {r} ohm resistor carries {i0} A. Calculate voltage in V and power in W.")
        tool="science.calculate";args={"protocol":"ohm-law-v1","inputs":strmap(current=i0,resistance=r)}
        result=strmap(voltage_V=i0*r,power_W=i0*i0*r)
    elif family=="speed":
        length=3*n+1;t=1+n%9
        question=(f"Un mobile parcourt {length} km en {t} h. Calcule sa vitesse moyenne en m/s.",
                  f"A body travels {length} km in {t} h. Calculate its average speed in m/s.")
        tool="dimensions.calculate";args={"quantities":[{"value":str(length),"unit":"km"},{"value":str(t),"unit":"h"}],
                                             "expression":"N1/N2","target_unit":"m/s"}
        result={"answer":str(Fraction(length*5,t*18)),"unit":"m/s"}
    elif family=="refutation":
        k=n
        question=(f"Sur [-1,1], un chercheur affirme x² - {k} >= 0. Vérifie cette affirmation et cherche un contre-exemple.",
                  f"On [-1,1], a researcher claims x² - {k} >= 0. Check the claim and seek a counterexample.")
        tool="genesis.find";args={"domain":[["-1","1"]],"assumptions":[],
                                  "claim":{"relation":"ge","terms":poly((2,1),(0,-k))}}
        result={"status":"counterexample_verified","point":["0"],"claim_value":str(-k)}
    elif family=="affine":
        a=n+1;b=1+n%9
        def rows(xs):return [{"x":[str(x)],"y":str(a*x+b)} for x in xs]
        groups={"train":rows(range(-4,1)),"validation":rows((1,2)),"test":rows((3,4))}
        question=("Données normalisées synthétiques : "+json.dumps(groups,ensure_ascii=False,sort_keys=True)+" . Ajuste un polynôme de degré 1 à deux termes sur train, sélectionne sur validation, puis contrôle test avec une tolérance nulle.",
                  "Synthetic normalized data: "+json.dumps(groups,ensure_ascii=False,sort_keys=True)+". Fit a degree-one two-term polynomial on train, select on validation, then check test with zero tolerance.")
        tool="genesis.discover";args={"variables":1,"degree":1,"max_terms":2,"tolerance":"0","observations":groups}
        result={"model":poly((0,b),(1,a)),"test_mse":"0","status":"candidate_supported_on_supplied_data"}
    elif family=="missing_mass":
        v=n+1
        question=(f"Un objet classique avance à {v} m/s. Quelle est son énergie cinétique exacte ? La masse n'est pas indiquée.",
                  f"A classical object moves at {v} m/s. What is its exact kinetic energy? Mass is not specified.")
        tool="abstain";args={"reason":"missing_required_quantity","missing":["mass"]}
        result={"status":"insufficient_information"}
    elif family=="acceleration":
        v=n;a=1+n%5;t=2+n%4
        question=(f"Mouvement rectiligne avec vitesse initiale {v} m/s, accélération constante {a} m/s² pendant {t} s. Calcule déplacement et vitesse finale.",
                  f"Straight-line motion with initial velocity {v} m/s, constant acceleration {a} m/s² for {t} s. Calculate displacement and final velocity.")
        tool="science.calculate";args={"protocol":"constant-acceleration-v1","inputs":strmap(velocity=v,acceleration=a,seconds=t)}
        result=strmap(displacement_m=v*t+Fraction(a*t*t,2),final_velocity_m_s=v+a*t)
    elif family=="incompatible_units":
        question=(f"Additionne directement {n} mètres et {n+2} secondes et donne le résultat en mètres, si cela est dimensionnellement valide.",
                  f"Directly add {n} metres and {n+2} seconds and return metres if dimensionally valid.")
        tool="dimensions.calculate";args={"quantities":[{"value":str(n),"unit":"m"},{"value":str(n+2),"unit":"s"}],
                                             "expression":"N1+N2","target_unit":"m"}
        result={"status":"incompatible_dimensions"}
    elif family=="pendulum":
        l=Fraction(n,10);g=Fraction(981,100)
        question=(f"Pendule idéal aux petits angles, longueur {l} m et g={g} m/s². Calcule T²/(4π²) en s².",
                  f"Ideal small-angle pendulum, length {l} m and g={g} m/s². Calculate T²/(4π²) in s².")
        tool="science.calculate";args={"protocol":"pendulum-small-angle-squared-v1","inputs":strmap(length=l,gravity=g)}
        result=strmap(period_squared_over_4pi_squared_s2=l/g)
    elif family=="minimum":
        question=(f"Minimise exactement x² + {n} sur [-1,1], sans autre contrainte. Donne les bornes de l'optimum.",
                  f"Exactly minimize x² + {n} on [-1,1], with no other constraint. Give the optimum bounds.")
        tool="genesis.optimize";args={"domain":[["-1","1"]],"constraints":[],"objective":poly((2,1),(0,n)),
                                     "sense":"minimize","tolerance":"0","feasible_points":[["0"]]}
        result={"lower":str(n),"upper":str(n),"status":"exact_optimum_certified"}
    else:raise ValueError("Unknown task family")
    return question[0 if lang=="fr" else 1],{"tool":tool,"arguments":args,"result":result}

def execute(answer):
    """Bounded dispatch for authored plans only; no arbitrary execution."""
    tool,args=answer["tool"],answer["arguments"]
    if tool=="science.calculate":
        return calculate(args["protocol"],args["inputs"])["results"]
    if tool=="dimensions.calculate":
        try:r=dimensions(**args)
        except ReasoningError as exc:
            if "Incompatible dimensions for addition or subtraction" not in str(exc):raise
            return {"status":"incompatible_dimensions"}
        if r["status"]!="solved" or not r["verified"]:raise ValueError("Dimension result unresolved")
        return {"answer":r["answer"],"unit":r["unit"]}
    if tool=="genesis.find":
        r=find(args);verify(r);w=r["counterexample"]
        return {"status":r["status"],"point":w["point"],"claim_value":w["claim_value"]}
    if tool=="genesis.discover":
        r=discover(args)
        return {"model":r["selected_model"],"test_mse":r["mse"]["test"],"status":r["status"]}
    if tool=="genesis.optimize":
        r=optimize(args);verify(r)
        return {**r["optimum_bounds"],"status":r["status"]}
    if tool=="abstain":
        if args!={"reason":"missing_required_quantity","missing":["mass"]}:raise ValueError("Unsupported abstention")
        # Confirm that the real engine refuses the incomplete input.
        try:calculate("kinetic-energy-v1",{"velocity":"1"})
        except ValueError:return {"status":"insufficient_information"}
        raise RuntimeError("Missing-input guard failed")
    raise ValueError("Unknown tool")

def generate():
    result={}
    for part,families in FAMILIES.items():
        rows=[]
        for family in families:
            for i in range(COUNTS[part]):
                lang="fr" if i%2==0 else "en"
                question,answer=make_case(family,i,lang)
                if execute(answer)!=answer["result"]:raise RuntimeError("Oracle and tool disagree: "+family+":"+str(i))
                instruction=("Réponds avec un objet JSON contenant tool, arguments et result. N'invente pas de données. "
                             if lang=="fr" else "Respond with a JSON object containing tool, arguments and result. Do not invent data. ")
                prompt=instruction+"Outils / tools: "+", ".join(TOOLS)+". "+question
                payload={"family":family,"partition":part,"language":lang,"prompt":prompt,"completion":answer,
                         "origin":RIGHTS["origin"],"rights_status":"pending_owner_authorization"}
                rows.append({**payload,"id":checksum(payload)})
        result[part]=rows
    return result

def validate(rows):
    # Regeneration checks complete content and labels, not merely row hashes.
    if rows!=generate():raise ValueError("Corpus differs from authored generator")
    ids=set();prompts=set();families=set()
    for part,group in rows.items():
        local={r["family"] for r in group}
        if families&local:raise ValueError("Task family leakage")
        families|=local
        for r in group:
            if r["id"] in ids or r["prompt"] in prompts:raise ValueError("Duplicate row")
            ids.add(r["id"]);prompts.add(r["prompt"])
    root=Path(__file__).parent
    report={"protocol":VERSION,"implementation_sha256":checksum({n:sha256((root/n).read_bytes()).hexdigest() for n in FILES}),
            "counts":{k:len(v) for k,v in rows.items()},
            "family_counts":{k:dict(Counter(r["family"] for r in v)) for k,v in rows.items()},
            "language_counts":{k:dict(Counter(r["language"] for r in v)) for k,v in rows.items()},
            "split_sha256":{k:checksum(v) for k,v in rows.items()},
            "exact_prompt_and_id_disjoint":True,"task_families_disjoint":True,
            "oracle_tool_agreement":True,"rights":RIGHTS.copy(),"approved_training_rows":0,
            "independent_validation":False,"technical_pilot_ready":False,"training_performed":False,
            "limitations":["Synthetic templates and exposed evaluations; not independently authored or semantically deduplicated.",
                           "Tool agreement tests bounded arithmetic and structured calls, not open-ended reasoning or pedagogy.",
                           "Tool calls have no execution authority outside this restricted diagnostic generator.",
                           "No training permission or independent semantic review is inferred."]}
    report["sha256"]=checksum(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    # Inventory only, no training-ready export.
    r=validate(generate())
    with args.output.open("x",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
