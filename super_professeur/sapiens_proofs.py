"""Bounded propositional proof checking and contradiction diagnosis."""
from .sapiens import logic_entailment,ReasoningError
from .sapiens_verify import logic_check

def checked_entailment(premises,conclusion):
    result=logic_entailment(premises,conclusion)
    if not logic_check({"premises":premises,"conclusion":conclusion},result):
        raise RuntimeError("Logical cross-check failed")
    return result

def consistency(premises):
    if not isinstance(premises,list) or len(premises)>12:
        raise ReasoningError("At most twelve premises")
    # A tautology is true under all assignments. Use a variable already in
    # the input when possible, to avoid increasing the eight-variable bound.
    def first(expr):
        for _ in range(13):
            if isinstance(expr,str):return expr
            if not isinstance(expr,list) or len(expr)<2:break
            expr=expr[1]
        raise ReasoningError("Invalid or deeply nested premise")
    name=first(premises[0]) if premises else "P"
    tautology=["implies",name,name]
    result=checked_entailment(premises,tautology)
    if result["premises_satisfiable"]:
        return {"status":"consistent","contradiction_indices":[],"verified":True,"method":"dual_truth_table"}
    core=list(range(len(premises)))
    for index in tuple(core):
        remaining=[i for i in core if i!=index]
        if not checked_entailment([premises[i] for i in remaining],tautology)["premises_satisfiable"]:
            core=remaining
    return {"status":"inconsistent","contradiction_indices":core,
            "verified":True,"method":"deletion_minimal_unsatisfiable_subset",
            "minimum_cardinality_guaranteed":False}

def proof(premises,conclusion,steps):
    """Rules are checked structurally AND by semantic entailment.
    Inconsistent premises never establish a teaching proof.
    """
    baseline=checked_entailment(premises,conclusion)
    if not baseline["premises_satisfiable"]:
        return {"status":"inconsistent_premises","verified":False,"diagnosis":consistency(premises)}
    if not isinstance(steps,list) or not 1<=len(steps)<=12:
        raise ReasoningError("Proof requires 1 to 12 steps")
    known=list(premises);trace=[]
    for index,item in enumerate(steps):
        if not isinstance(item,dict) or set(item)!={"rule","refs","expression"}:
            raise ReasoningError("Invalid proof step")
        rule,refs,expr=item["rule"],item["refs"],item["expression"]
        if not isinstance(refs,list) or not 1<=len(refs)<=2 or any(type(i) is not int or not 0<=i<len(known) for i in refs):
            raise ReasoningError("References must point to earlier statements")
        args=[known[i] for i in refs]
        semantic=checked_entailment(args,expr)
        def is_op(x,op):
            return isinstance(x,list) and len(x)==3 and x[0]==op
        a=args[0];b=args[1] if len(args)==2 else None
        if rule=="reiterate":ok=len(args)==1 and expr==a
        elif rule=="modus_ponens":ok=len(args)==2 and ((is_op(a,"implies") and a[1]==b and a[2]==expr) or (is_op(b,"implies") and b[1]==a and b[2]==expr))
        elif rule=="and_intro":ok=len(args)==2 and expr==["and",a,b]
        elif rule=="and_elim":ok=len(args)==1 and is_op(a,"and") and expr in a[1:]
        elif rule=="modus_tollens":
            def mt(imp,negated):
                return is_op(imp,"implies") and negated==["not",imp[2]] and expr==["not",imp[1]]
            ok=len(args)==2 and (mt(a,b) or mt(b,a))
        elif rule=="hypothetical_syllogism":
            def hs(x,y):
                return is_op(x,"implies") and is_op(y,"implies") and x[2]==y[1] and expr==["implies",x[1],y[2]]
            ok=len(args)==2 and (hs(a,b) or hs(b,a))
        else:raise ReasoningError("Unsupported proof rule")
        accepted=ok and semantic["entailed"] and semantic["premises_satisfiable"]
        trace.append({"index":len(known),"rule":rule,"expression":expr,"accepted":accepted})
        if not accepted:
            return {"status":"invalid_proof","verified":False,"failed_step":index+1,"trace":trace,
                    "counterexample":semantic["counterexample"]}
        known.append(expr)
    complete=known[-1]==conclusion and baseline["entailed"]
    return {"status":"proved" if complete else "valid_but_incomplete","verified":complete,
            "trace":trace,"scope":"bounded_propositional_logic","external_peer_review":False}
