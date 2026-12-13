"""Bounded candidate selection: assisted arithmetic, not autonomous planning."""
import json
import re
from itertools import product
from .sapiens_indexed import quantities,inspect
from .sapiens import ReasoningError
from .contracts import ModelRequest
from .providers import ProviderError

OPS=("+","-","*","/")
def options(question):
    rows=quantities(question)
    n=len(rows)
    if n not in (2,3):return []
    # Enumerate a small fixed family. Never use benchmark answers to construct or rank it.
    if n==2:
        expressions=["N1+N2","N1-N2","N2-N1","N1*N2","N1/N2","N2/N1"]
    else:
        expressions=[f"(N1{a}N2){b}N3" for a,b in product(OPS,repeat=2)]
        expressions += [f"N1{a}(N2{b}N3)" for a,b in product(OPS,repeat=2)]
        expressions += ["N3-(N1*N2)","N3/(N1*N2)","(N2-N1)*N3","(N2-N1)/N3"]
    seen=set();candidates=[]
    for expr in expressions:
        result=inspect(expr,question)
        if result["status"]!="candidate":continue
        # Deduplicate identical expression strings, never merge different methods
        # merely because their numerical answers happen to coincide.
        if expr in seen:continue
        seen.add(expr)
        candidates.append({"id":"C"+str(len(candidates)+1),"expression":expr})
    return candidates

def select(text,candidates):
    if not isinstance(text,str) or len(text)>100:raise ReasoningError("Invalid selection")
    text=text.strip()
    if text=="NONE":return None
    if not re.fullmatch(r"C[1-9][0-9]?",text):raise ReasoningError("Expected one candidate ID or NONE")
    selected=next((c for c in candidates if c["id"]==text),None)
    if selected is None:raise ReasoningError("Unknown candidate")
    return selected

PROMPT=("Choose the expression that answers the question, not the largest or smallest result. "
        "N1,N2,N3 refer to quantities in order. The choices may all be wrong. "
        "Return only one candidate ID, e.g. C3, or NONE if none fits. "
        "Do not calculate the answer. Data: ")

async def propose(provider,question):
    candidates=options(question)
    base={"verified":False,"semantic_verified":False,"eligible_for_teaching_as_fact":False,
          "scope":"bounded assisted selection; not autonomous decomposition",
          "candidate_count":len(candidates)}
    if not candidates:return {**base,"status":"unsupported_quantity_count","model_calls":0}
    payload={"question":question,"quantities":quantities(question),"choices":candidates}
    try:
        response=await provider.generate(ModelRequest(PROMPT+json.dumps(payload,ensure_ascii=False),16))
    except ProviderError:
        return {**base,"status":"provider_unavailable","model_calls":1}
    try:chosen=select(response.text,candidates)
    except ReasoningError:return {**base,"status":"invalid_selection","model_calls":1,"provider":response.provider}
    if chosen is None:return {**base,"status":"abstained","model_calls":1,"provider":response.provider}
    result=inspect(chosen["expression"],question)
    if result["status"]!="candidate":return {**base,"status":"calculation_unresolved","model_calls":1}
    return {**result,**base,"status":"candidate","selection":chosen,"model_calls":1,
            "provider":response.provider,"requires_human_review":True}
