"""Offline cross-check. The caller must supply reviewed requirements and mappings.
No inference, training, automatic certification, or external service calls.
"""
from fractions import Fraction
import re
from .sapiens_v7_uncertainty import assess
from .sapiens_v7_numeric_bridge import recover, expression_plan
from .sapiens_v7_logic import verify_plan

# Match the native indexed quantity grammar, including token boundaries.
QUANTITY_TOKEN = re.compile(r"(?<![\w.,])[-+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,30})(?:\.[0-9]{1,12})?(?![\w]|[.,][0-9])")


def evaluate(question, raw, requirements, evidence, quantity_fields, inspector, *, allow_percent=False):
    gate = assess(requirements, evidence, raw)
    base = dict(status='abstain', raw_output=gate['raw_output'], uncertainty=gate,
                semantic_verified=False, eligible_for_teaching_as_fact=False,
                neural_score_changed=False, training_performed=False, qualification_performed=False)
    if gate['status'] != 'candidate':
        return dict(base, reason=gate['reason'])
    if (type(quantity_fields) is not dict or not all(isinstance(k,str) and isinstance(v,str)
            for k,v in quantity_fields.items()) or len(quantity_fields)!=len(gate['facts'])
            or set(quantity_fields.values()) != set(gate['facts'])):
        return dict(base, reason='invalid_reviewed_mapping')
    values = {k:gate['facts'][v]['value'] for k,v in quantity_fields.items()}
    bridge = recover(question, raw, inspector)
    if bridge['status'] != 'candidate': return dict(base, reason=bridge['reason'])
    try:
        receipt = bridge.get('inspector_quantities')
        if type(receipt) is not list or not 1 <= len(receipt) <= 32:
            return dict(base, reason='missing_quantity_receipt')
        matches = list(QUANTITY_TOKEN.finditer(question))
        indexed = {}
        end = 0
        for i, item in enumerate(receipt, 1):
            if (type(item) is not dict or item.get('id') != f'N{i}'
                    or type(item.get('value')) is not str or len(item['value']) > 80
                    or type(item.get('span')) is not list or len(item['span']) != 2
                    or any(type(n) is not int for n in item['span'])):
                return dict(base, reason='invalid_quantity_receipt')
            a, b = item['span']
            if (not end <= a < b <= len(question) or i > len(matches)
                    or (a, b) != matches[i-1].span()):
                return dict(base, reason='invalid_quantity_receipt')
            literal = question[a:b]
            if not re.fullmatch(r'[-+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,30})(?:\.[0-9]{1,12})?', literal):
                return dict(base, reason='invalid_quantity_receipt')
            if Fraction(literal.replace(',', '')) != Fraction(item['value']):
                return dict(base, reason='invalid_quantity_receipt')
            indexed[item['id']] = Fraction(item['value'])
            end = b
        if any(k not in indexed or Fraction(v) != indexed[k] for k,v in values.items()):
            return dict(base, reason='quantity_mapping_mismatch')
        if len(receipt) != len(matches):
            return dict(base, reason='invalid_quantity_receipt')
        plan = expression_plan(bridge['expression'])
        logic = verify_plan(values, plan, allow_percent=allow_percent)
        if logic['status'] != 'candidate' or Fraction(logic['answer']) != Fraction(bridge['answer']):
            return dict(base, reason='arithmetic_crosscheck_failed')
    except (ValueError,TypeError,ArithmeticError,KeyError):
        return dict(base, reason='arithmetic_crosscheck_failed')
    return dict(base,status='candidate',reason='semantic_review_required',answer=logic['answer'],
                expression=bridge['expression'],trace=logic['trace'],tool_assisted=True,
                arithmetic_checked=True,unused_quantities=logic['unused_quantities'])
