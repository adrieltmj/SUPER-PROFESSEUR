"""Bounded offline arithmetic-plan checker; not a neural or semantic verifier."""
import re
from fractions import Fraction

REF = re.compile(r'N[1-9][0-9]?')
STEP = re.compile(r'S[1-9][0-9]?')
NUM = re.compile(r'-?[0-9]{1,30}(?:/[1-9][0-9]{0,29}|\.[0-9]{1,12})?')
OPS = {'add': lambda a,b:a+b, 'sub':lambda a,b:a-b,
       'mul':lambda a,b:a*b, 'div':lambda a,b:a/b}


def verify_plan(quantities, plan, *, allow_percent=False):
    """quantities: trusted extraction {N1: '12', ...}; plan: ordered DAG.
    Only prior steps may be referenced. Every step must contribute to the answer.
    Constants are explicit: C0, C1, and C100 only when caller permits percentage.
    """
    base = dict(status='abstain', arithmetic_checked=False, semantic_verified=False,
                neural_score_changed=False, eligible_for_teaching_as_fact=False)
    def fail(reason): return dict(base, reason=reason)
    if type(quantities) is not dict or not 1 <= len(quantities) <= 32:
        return fail('invalid_quantities')
    if type(plan) is not dict or set(plan) != {'steps','answer'}:
        return fail('invalid_plan')
    steps=plan['steps']
    if type(steps) is not list or not 1 <= len(steps) <= 8:
        return fail('step_budget')
    values={}; deps={}; trace=[]
    try:
        for k,v in quantities.items():
            if not isinstance(k,str) or not REF.fullmatch(k) or not isinstance(v,str) or not NUM.fullmatch(v):
                return fail('invalid_quantities')
            values[k]=Fraction(v)
        values.update(C0=Fraction(0),C1=Fraction(1))
        if allow_percent is True: values['C100']=Fraction(100)
        for i,s in enumerate(steps,1):
            if type(s) is not dict or set(s)!={'id','op','args'} or s['id']!=f'S{i}':
                return fail('invalid_step')
            op=s['op']; args=s['args']
            if not isinstance(op,str) or op not in OPS or type(args) is not list or len(args)!=2:
                return fail('invalid_operation')
            if any(not isinstance(a,str) or a not in values for a in args):
                return fail('unknown_or_forward_reference')
            v=OPS[op](*(values[a] for a in args))
            if max(v.numerator.bit_length(),v.denominator.bit_length())>256:
                return fail('numeric_budget')
            values[s['id']]=v; deps[s['id']]=tuple(args)
            trace.append(dict(id=s['id'],op=op,args=list(args),result=str(v)))
        final=plan['answer']
        if not isinstance(final,str) or final!=f'S{len(steps)}':return fail('invalid_answer_reference')
        stack=[final]; seen=set(); used=set()
        while stack:
            ref=stack.pop()
            if ref in seen:continue
            seen.add(ref)
            if ref in deps:stack.extend(deps[ref])
            elif REF.fullmatch(ref):used.add(ref)
        if not set(deps)<=seen:return fail('unused_step')
        if not used:return fail('no_grounded_quantity')
    except ZeroDivisionError:return fail('division_by_zero')
    except (ValueError,TypeError,ArithmeticError):return fail('invalid_arithmetic')
    return dict(base,status='candidate',reason='semantic_review_required',arithmetic_checked=True,
                answer=str(values[final]),trace=trace,used_quantities=sorted(used),
                unused_quantities=sorted(set(quantities)-used),tool_assisted=True)
