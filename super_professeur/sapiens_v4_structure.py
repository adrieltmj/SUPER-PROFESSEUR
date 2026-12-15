"""V4 structural contrast: discriminate operator, sign, and operand roles.

Candidates are generated from a bounded grammar, not from held-out answers.
Training negatives are selected only for canonical new V4 training rows.
No model training or download on import.
"""
from itertools import permutations, product
from fractions import Fraction
from collections import Counter
import re

from .sapiens_curriculum_v4 import generate, validate
from .sapiens_curriculum import digest
from .sapiens_training import encode
from .sapiens_contrastive_v3 import completion_nll

MARGIN=0.5
WEIGHT=0.25
PATTERN=re.compile(r"(N[123])([*/])(N[123])([+-])(N[123])")


def structure(expression):
    match=PATTERN.fullmatch(expression)
    if not match:raise ValueError("Outside V4 structural grammar")
    a,op,b,sign,c=match.groups()
    if len({a,b,c})!=3:raise ValueError("Each role must occur once")
    if op=="*" and a>b:a,b=b,a
    return a,op,b,sign,c


def grammar():
    return sorted({structure(a+op+b+sign+c)
                   for (a,b,c),op,sign in product(permutations(("N1","N2","N3")),("*/"),("+-"))})


def expression(key):
    return "".join(key)


def value(key,values):
    a,op,b,sign,c=key
    lookup={"N"+str(i+1):Fraction(v) for i,v in enumerate(values)}
    x,y,z=lookup[a],lookup[b],lookup[c]
    base=x*y if op=="*" else x/y
    return base+z if sign=="+" else base-z


def alternatives(row):
    """One wrong-sign, wrong-operation and wrong-role candidate when available."""
    key=structure(row["chosen"])
    expected=Fraction(row["expected"])
    if len(row["values"])!=3 or value(key,row["values"])!=expected:
        raise ValueError("Inconsistent ground truth")
    a,op,b,sign,c=key
    groups={"sign":[],"operation":[],"roles":[]}
    for candidate in grammar():
        if candidate==key or value(candidate,row["values"])==expected:continue
        aa,oo,bb,ss,cc=candidate
        if (aa,oo,bb,cc)==(a,op,b,c) and ss!=sign:
            groups["sign"].append(candidate)
        elif ss==sign and oo!=op and cc==c and {aa,bb}=={a,b}:
            groups["operation"].append(candidate)
        elif oo==op and ss==sign and (aa,bb,cc)!=(a,b,c):
            groups["roles"].append(candidate)
    # Stable selection and no accidental numerical aliases.
    result={name:expression(items[0]) for name,items in groups.items() if items}
    if "sign" not in result or len(result)<2:raise ValueError("Insufficient structural contrasts")
    return result


def build(rows):
    splits=generate();manifest=validate(splits)
    if rows!=splits["train"]:raise ValueError("Only canonical V4 train rows allowed")
    records=[]
    for row in rows:
        if row["origin"]=="original_synthetic_v4":
            records.append({"id":row["id"],"negatives":alternatives(row)})
    return records,{"corpus_sha256":manifest["corpus_sha256"],
                    "structural_sha256":digest(records),"rows":len(records),
                    "negative_types":dict(Counter(k for r in records for k in r["negatives"])),
                    "training_performed":False,"automatic_promotion":False}


def encode_structure(tokenizer,row,negatives):
    positive=encode(tokenizer,row)
    negative=[encode(tokenizer,{**row,"chosen":text}) for text in negatives.values()]
    if not negative or any(x==positive for x in negative):
        raise ValueError("Tokenization collapsed structural contrast")
    return positive,negative


def objective(torch,positive,negative,mask):
    """Mean SFT plus hardest valid negative margin per example."""
    if positive.ndim!=1 or negative.ndim!=2 or negative.shape[0]!=positive.shape[0]:
        raise ValueError("Invalid structural loss shapes")
    if mask.shape!=negative.shape or mask.dtype!=torch.bool or not positive.numel():
        raise ValueError("Invalid structural mask")
    if not mask.any(dim=1).all() or not torch.isfinite(positive).all() or not torch.isfinite(negative[mask]).all():
        raise ValueError("Missing or nonfinite structural loss")
    hardest=negative.masked_fill(~mask,float("inf")).min(dim=1).values
    sft=positive.mean()
    contrast=torch.relu(MARGIN+positive-hardest).mean()
    return sft+WEIGHT*contrast,sft,contrast
