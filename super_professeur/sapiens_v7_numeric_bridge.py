"""Offline, tool-assisted numerical recovery. Never changes neural scores or weights.
Pass sapiens_indexed.inspect as inspector in the real application.
"""
import re
from fractions import Fraction
from typing import Callable

TOKEN = re.compile(r'N[1-9][0-9]?|100|[01]|[()+*/-]')
NUMBER = re.compile(r'-?\d{1,30}(?:/[1-9]\d{0,29}|\.\d{1,12})?')


def expression_plan(expr):
    """Parse bounded binary arithmetic without merging whitespace-separated tokens."""
    if not isinstance(expr, str) or not 0 < len(expr) <= 300:
        raise ValueError('expression budget')
    lexer = re.compile(r'N[1-9][0-9]?|100|[01]|[()+*/-]|[ \t]+')
    tokens = []
    at = 0
    while at < len(expr):
        m = lexer.match(expr, at)
        if not m: raise ValueError('invalid token')
        if not m.group().isspace(): tokens.append(m.group())
        at = m.end()
    i = 0
    steps = []
    def parse(min_prec=0, depth=0):
        nonlocal i
        if depth > 16 or i >= len(tokens): raise ValueError('invalid expression')
        token = tokens[i]; i += 1
        if token == '(':
            left = parse(0, depth+1)
            if i >= len(tokens) or tokens[i] != ')': raise ValueError('missing parenthesis')
            i += 1
        elif re.fullmatch(r'N[1-9][0-9]?', token): left = token
        elif token in ('0','1','100'): left = 'C'+token
        else: raise ValueError('invalid operand')
        precedence = {'+':1,'-':1,'*':2,'/':2}
        operations = {'+':'add','-':'sub','*':'mul','/':'div'}
        while i < len(tokens) and tokens[i] in precedence and precedence[tokens[i]] >= min_prec:
            op = tokens[i]; i += 1
            right = parse(precedence[op]+1, depth+1)
            if len(steps) >= 8: raise ValueError('step budget')
            left_id = f'S{len(steps)+1}'
            steps.append(dict(id=left_id, op=operations[op], args=[left,right]))
            left = left_id
        return left
    answer = parse()
    if i != len(tokens) or not steps or not any(t.startswith('N') for t in tokens):
        raise ValueError('incomplete or ungrounded expression')
    return dict(steps=steps, answer=answer)


def recover(question: str, raw: str, inspector: Callable, *, kind: str = 'method') -> dict:
    result = {'raw_output': raw, 'status': 'abstain', 'reason': 'invalid_format',
              'tool_assisted': False, 'semantic_verified': False,
              'eligible_for_teaching_as_fact': False, 'neural_score_changed': False}
    if kind != 'method':
        return {**result, 'reason': 'unsupported_question_kind'}
    if not isinstance(question, str) or not 0 < len(question) <= 2000 or not isinstance(raw, str) or not 0 < len(raw) <= 1024:
        return result
    lines = raw.strip().splitlines()
    claimed = None
    if len(lines) == 2 and lines[0].startswith('EXPR: ') and lines[1].startswith('ANSWER: '):
        expr, claimed = lines[0][6:].strip(), lines[1][8:].strip()
        if not NUMBER.fullmatch(claimed):
            return result
    elif len(lines) == 1:
        expr = lines[0].removeprefix('EXPR: ').strip()
    else:
        return result
    if not 0 < len(expr) <= 300 or not re.fullmatch(r'[N0-9()+*/ \t-]+', expr):
        return result
    try:
        expression_plan(expr)
    except ValueError:
        return result
    try:
        checked = inspector(expr, question)
        if checked.get('status') != 'candidate' or checked.get('arithmetic_checked') is not True:
            return {**result, 'reason': 'unverified_arithmetic'}
        value = str(checked['answer'])
        if not NUMBER.fullmatch(value):
            return {**result, 'reason': 'invalid_checked_value'}
        if claimed is not None and Fraction(claimed) != Fraction(value):
            return {**result, 'reason': 'inconsistent_claim'}
    except Exception:
        return {**result, 'reason': 'inspector_rejected'}
    return {**result, 'status': 'candidate', 'reason': 'semantic_review_required',
            'tool_assisted': True, 'expression': expr, 'answer': value,
            'candidate_output': f'EXPR: {expr}\nANSWER: {value}',
            'arithmetic_checked': True, 'inspector_quantities': checked.get('quantities')}
