"""Offline evidence sufficiency guard; no neural inference or semantic verification.
Caller supplies task requirements and extracted evidence from a reviewed schema.
"""
from fractions import Fraction
import re

KEY = re.compile(r'[a-z][a-z0-9_]{0,39}')
NUMBER = re.compile(r'-?[0-9]{1,30}(?:/[1-9][0-9]{0,29}|\.[0-9]{1,12})?')
SOURCE = re.compile(r'[A-Za-z0-9_.:-]{1,80}')
UNITS = frozenset({'count', 'min', 's', 'min/count', 's/count', 'g', 'kg', 'ml', 'ml/min', 'credit', 'credit/count', 'percent', 'ratio'})


def assess(requirements, evidence, raw_output):
    """requirements: {field: {'unit': str, 'domain': 'nonnegative'|'positive'|'any'}}.
    evidence: [{field, value, unit, source}]. Inputs must come from the caller's
    trusted extraction, never a model's unsupported claims. No unit conversion.
    A complete schema does not establish truth, semantics, or correct reasoning.
    """
    base = dict(status='abstain', reason='invalid_input', missing=[], conflicts=[],
                facts={}, raw_output=raw_output if isinstance(raw_output, str) and len(raw_output)<=1024 else None,
                neural_score_changed=False, semantic_verified=False,
                eligible_for_teaching_as_fact=False, confidence=None)
    def result(**kw): return {**base, **kw}
    if type(requirements) is not dict or not 1<=len(requirements)<=32 or type(evidence) is not list or len(evidence)>64:
        return result()
    if base['raw_output'] is None or not base['raw_output'].strip(): return result(reason='invalid_model_output')
    for field, spec in requirements.items():
        if not isinstance(field,str) or not KEY.fullmatch(field) or type(spec) is not dict or set(spec)!={'unit','domain'}:
            return result(reason='invalid_schema')
        if not isinstance(spec['unit'],str) or spec['unit'] not in UNITS or not isinstance(spec['domain'],str) or spec['domain'] not in ('any','positive','nonnegative'):
            return result(reason='invalid_schema')
    values={}; sources={}; conflicts=set()
    for row in evidence:
        if type(row) is not dict or set(row)!={'field','value','unit','source'} or any(not isinstance(v,str) for v in row.values()):
            return result(reason='invalid_evidence')
        field=row['field']; value=row['value']; unit=row['unit']; source=row['source']
        if field not in requirements or not SOURCE.fullmatch(source) or not NUMBER.fullmatch(value):
            return result(reason='invalid_evidence')
        spec=requirements[field]
        if unit!=spec['unit']: return result(reason='unit_mismatch')
        val=Fraction(value)
        if (spec['domain']=='positive' and val<=0) or (spec['domain']=='nonnegative' and val<0) or (unit=='count' and val.denominator!=1):
            return result(reason='domain_violation')
        if field in values and values[field]!=val: conflicts.add(field)
        else: values[field]=val
        sources.setdefault(field,set()).add(source)
    missing=sorted(set(requirements)-set(values))
    if conflicts: return result(reason='conflicting_evidence', conflicts=sorted(conflicts), missing=missing)
    if missing: return result(reason='missing_evidence', missing=missing, candidate_output='UNKNOWN',
                               tool_assisted=True)
    facts={k:dict(value=str(values[k]),unit=requirements[k]['unit'],sources=sorted(sources[k])) for k in sorted(values)}
    if raw_output.strip()=='UNKNOWN':
        return result(reason='model_abstained_despite_complete_schema', facts=facts)
    return result(status='candidate',reason='schema_complete_review_required', facts=facts,
                  tool_assisted=True)
