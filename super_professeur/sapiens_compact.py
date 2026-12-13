"""Bounded model proposal protocol and capability-aware selection."""
import json
from .contracts import ModelRequest
from .providers import ProviderError
from .sapiens import Step,ReasoningError
from .sapiens_planner import validate_step,reject_duplicate_keys

PROMPT=("Convert the user task into a single arithmetic operation. "
        'Output ONLY compact JSON, example: {"op":"add","a":"2","b":"3"}. '
        "Allowed op: add, subtract, multiply, divide. Operands must be numeric strings. "
        'If not a single arithmetic task return {"unsupported":true}. Task: ')

def parse_compact(text):
    if not isinstance(text,str) or len(text)>2000:raise ReasoningError("Invalid proposal length")
    text=text.strip()
    # Accept a single complete fenced JSON object, never extra prose or a partial object.
    if text.startswith("```json\n") and text.endswith("\n```"):
        text=text[8:-4].strip()
    try:data=json.loads(text,object_pairs_hook=reject_duplicate_keys)
    except (ValueError,RecursionError) as exc:raise ReasoningError("Invalid compact JSON") from exc
    if isinstance(data,dict) and set(data)=={"unsupported"} and data["unsupported"] is True:return None
    if not isinstance(data,dict) or set(data)!={"op","a","b"}:raise ReasoningError("Invalid compact proposal")
    if not all(isinstance(data[k],str) for k in data):raise ReasoningError("Invalid compact field types")
    step=Step("s1","arithmetic",{"operation":data["op"],"a":data["a"],"b":data["b"]})
    validate_step(step)
    return step

async def propose_compact(provider,goal):
    if not isinstance(goal,str) or not goal.strip() or len(goal)>300:raise ReasoningError("Invalid goal")
    result=await provider.generate(ModelRequest(PROMPT+json.dumps(goal,ensure_ascii=False),96))
    try:step=parse_compact(result.text)
    except ReasoningError:return {"status":"invalid_model_plan","executed":False,"verified":False,"steps":[],"provider":result.provider}
    if step is None:return {"status":"unsupported_goal","executed":False,"verified":False,"steps":[],"provider":result.provider}
    return {"status":"unverified_model_plan","executed":False,"verified":False,"provider":result.provider,
            "steps":[{"id":step.id,"tool":step.tool,"inputs":step.inputs,"dependencies":[]}],"requires_explicit_execution":True}

async def compare_proposals(providers,goal):
    """At most two providers. Agreement is not truth; all output remains a proposal."""
    if not 1<=len(providers)<=2:raise ReasoningError("One or two providers required")
    records=[]
    for provider in providers:
        try:records.append(await propose_compact(provider,goal))
        except ProviderError:records.append({"status":"provider_unavailable","steps":[]})
    usable=[r for r in records if r["status"]=="unverified_model_plan"]
    if len(usable)==2:
        status="agreement" if usable[0]["steps"]==usable[1]["steps"] else "disagreement"
    elif usable:status="single_proposal"
    else:status="no_valid_proposal"
    return {"status":status,"proposals":records,"executed":False,"verified":False,
            "requires_explicit_execution":True}
