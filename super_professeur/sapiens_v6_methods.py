"""V6 stage 03: grounded, reproducible mathematical method supervision."""
import json
from collections import Counter
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_indexed import quantities,inspect
from .sapiens_independent import number
from .sapiens_v4_balanced import normalize
from .sapiens_v4_cache import canonical
from .sapiens_v5_adaptive import exclusions
from .sapiens_v5_science import CALC,oracle as science_oracle
from .sapiens_v5_generalization import SCENARIOS,render,oracle as general_oracle,corrective_corpus
from .sapiens_v5_audit import evidence

VERSION="v6-method-1"
SECOND={"momentum":"N1*(N2-N3)","electricity":"N1*N2*N2",
        "thermal":"N1*N2*N3","waves":"N1/N2*N3",
        "density":"N1/N2*N3","energy":"N1*N2*N3/100"}

def reference(row):
    family=row["family"]
    if family in CALC:
        expected=str(science_oracle(family,row["parameters"])[row["task"]])
        expr=row["chosen"] if row["task"]==0 else SECOND[family]
    elif family.startswith("generalization_"):
        family=family.removeprefix("generalization_")
        expected=str(general_oracle(family,row["parameters"]))
        if row["kind"]=="indexed":expr=row["chosen"]
        else:
            offset=0 if row["language"]=="en" else 3
            q,expr=render(family,SCENARIOS[family][offset+2],row["parameters"])
            if q!=row["question"]:raise ValueError("Analogy question mismatch")
    else:raise ValueError("Unsupported method family")
    if row.get("expected",row["chosen"])!=expected:raise ValueError("Oracle mismatch")
    result=inspect(expr,row["question"])
    if result.get("status")!="candidate" or result.get("answer")!=expected or result.get("arithmetic_checked") is not True:
        raise ValueError("Unverified arithmetic reference")
    return expr,expected,result

def prompt_for(row):
    instruction=("Choose the quantity references and arithmetic operations needed to solve the problem. "
                 "Use only the provided N labels and allowed constants 0, 1 (100 only for percentages). "
                 "Return two lines: EXPR: <expression> then ANSWER: <exact integer or fraction>."
                 if row["language"]=="en" else
                 "Choisis les données utiles et les opérations nécessaires. Utilise seulement les indices N fournis "
                 "et les constantes autorisées 0, 1 (100 uniquement pour les pourcentages). "
                 "Renvoie deux lignes : EXPR: <expression> puis ANSWER: <entier ou fraction exacte>.")
    return instruction+" "+json.dumps({"question":row["question"],"quantities":quantities(row["question"])},ensure_ascii=False)

def grade_method(row,output):
    """Strict canonical expression criterion; not a semantic proof or free-form grader."""
    fail={"format_correct":False,"method_correct":False,"answer_correct":False,"consistent":False,"correct":False}
    if not isinstance(output,str) or len(output)>1024:return fail
    lines=output.strip().splitlines()
    if len(lines)!=2 or not lines[0].startswith("EXPR: ") or not lines[1].startswith("ANSWER: "):return fail
    expr=lines[0][6:].strip();answer=lines[1][8:].strip()
    method="".join(expr.split())=="".join(row["expression"].split())
    try:
        value=number(answer)
        checked=inspect(expr,row["question"])
        consistent=checked.get("status")=="candidate" and number(checked["answer"])==value
        answer_ok=value==number(row["expected"])
    except (ValueError,TypeError,KeyError,ArithmeticError,RecursionError):
        consistent=False;answer_ok=False
    # Parser-specific failures must also be treated as rejected proposals.
    except Exception as e:
        from .sapiens import ReasoningError
        if not isinstance(e,ReasoningError):raise
        consistent=False;answer_ok=False
    return {"format_correct":True,"method_correct":method,"answer_correct":answer_ok,
            "consistent":consistent,"correct":method and answer_ok and consistent}

@canonical
def generate():
    held=exclusions()|{normalize(r["prompt"]) for rows in evidence().values() for r in rows}
    held_questions={normalize(r["question"]) for rows in evidence().values() for r in rows}
    seen=set();rows=[]
    for original in corrective_corpus():
        family=original["family"]
        if family not in CALC and not family.startswith("generalization_"):continue
        if original["split"]!="train" or normalize(original["question"]) in held_questions:raise ValueError("Heldout question overlap")
        expr,expected,checked=reference(original)
        prompt=prompt_for(original);p=normalize(prompt)
        if p in held or p in seen:raise ValueError("Method prompt overlap")
        seen.add(p)
        all_refs={q["id"] for q in checked["quantities"]}
        used=set(checked["used_quantities"])
        if not used or not used<=all_refs:raise ValueError("Invalid quantity grounding")
        row={"origin":VERSION,"split":"train","source_id":original["id"],
             "family":family,"language":original["language"],"group":original["group"],
             "question":original["question"],"prompt":prompt,"kind":"method",
             "expression":expr,"expected":expected,"chosen":"EXPR: "+expr+"\nANSWER: "+expected,
             "used_quantities":sorted(used),"unused_quantities":sorted(all_refs-used),
             "arithmetic_checked":True,"semantic_verified":False}
        row["id"]=digest(row)
        if not grade_method(row,row["chosen"])["correct"]:raise ValueError("Invalid method target")
        rows.append(row)
    if len(rows)!=320 or len({r["source_id"] for r in rows})!=320 or Counter(r["language"] for r in rows)!={"en":160,"fr":160}:
        raise ValueError("Unexpected method coverage")
    return rows

def audit(rows):
    if rows!=generate():raise ValueError("Noncanonical method corpus")
    return {"examples":len(rows),"languages":dict(Counter(r["language"] for r in rows)),
            "families":dict(Counter(r["family"] for r in rows)),
            "with_unused_quantities":sum(bool(r["unused_quantities"]) for r in rows),
            "corpus_sha256":digest(rows),"exact_v5_holdout_overlap":0,
            "arithmetic_rechecked":True,"independent_semantic_review":False,
            "tokenizer_checked":False,"training_performed":False,"release_ready":False}

if __name__=="__main__":print(json.dumps(audit(generate()),indent=2))
