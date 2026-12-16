"""Isolated, synthetic formatting rehearsal; no model or training execution."""
import hashlib
import json
import re
from fractions import Fraction

TRAINING_ENABLED = False
VERSION = 'v7-format-mastery-1'
EXPR = re.compile(r'(?:N[1-9][0-9]?|100|[01]|[()+*/ \t-])+', re.ASCII)
NUMBER = re.compile(r'-?(?:0|[1-9][0-9]{0,29})(?:/[1-9][0-9]{0,29})?', re.ASCII)
TOKEN = re.compile(r'N[0-9]+|[0-9]+|[()+*/-]')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def grade(row, output):
    result = dict(format_correct=False, references_valid=False, transcription_correct=False, correct=False)
    if not isinstance(output, str) or len(output) > 512:
        return result
    lines = output.strip().splitlines()
    if len(lines) != 2 or not lines[0].startswith('EXPR: ') or not lines[1].startswith('ANSWER: '):
        return result
    expression, answer = lines[0][6:].strip(), lines[1][8:].strip()
    if not EXPR.fullmatch(expression) or not NUMBER.fullmatch(answer):
        return result
    tokens = TOKEN.findall(expression)
    # Parse a restricted expression grammar, never eval model text.
    pos = 0
    refs = set()
    def atom():
        nonlocal pos
        if pos >= len(tokens):
            raise ValueError('Missing operand')
        token = tokens[pos]; pos += 1
        if token == '(':
            term()
            if pos >= len(tokens) or tokens[pos] != ')':
                raise ValueError('Missing closing parenthesis')
            pos += 1
        elif token.startswith('N'):
            refs.add(token)
        elif token not in ('0', '1', '100'):
            raise ValueError('Invalid operand')
    def term():
        nonlocal pos
        atom()
        while pos < len(tokens) and tokens[pos] in ('+', '-', '*', '/'):
            pos += 1; atom()
    try:
        term()
        if pos != len(tokens) or not refs:
            return result
    except (ValueError, RecursionError):
        return result
    result['format_correct'] = True
    result['references_valid'] = refs <= set(row['labels']) and all(t not in ('100',) or row['allow_percent'] for t in tokens)
    result['transcription_correct'] = (''.join(expression.split()) == ''.join(row['expression'].split()) and Fraction(answer) == Fraction(row['answer']))
    result['correct'] = all(result[k] for k in ('format_correct', 'references_valid', 'transcription_correct'))
    return result


def corpus():
    rows = []
    for i in range(32):
        a, b = 11+i, 2+i%7
        expr, answer = [ ('N1+N2', a+b), ('N1-N2', a-b), ('N1*N2', a*b), ('N1/N2', Fraction(a,b)) ][i%4]
        group = digest([VERSION, i])
        split = 'feedback' if i%4 == (i//4)%4 else 'train'
        for lang in ('en', 'fr'):
            instruction = ('Copy the supplied expression and answer into exactly two lines: EXPR: expression and ANSWER: answer. Do not solve a problem.' if lang == 'en' else 'Recopie l’expression et la réponse fournies sur exactement deux lignes : EXPR: expression et ANSWER: réponse. Ne résous aucun problème.')
            row = dict(version=VERSION, group=group, split=split, language=lang, labels=['N1','N2'], allow_percent=False, expression=expr, answer=str(answer), prompt=f'{instruction}\nExercise {i+1}; expression={expr}; answer={answer}', chosen=f'EXPR: {expr}\nANSWER: {answer}')
            row['id'] = digest(row)
            rows.append(row)
    return rows


def audit():
    rows = corpus()
    train = [r for r in rows if r['split']=='train']
    feedback = [r for r in rows if r['split']=='feedback']
    if len(train) != 48 or len(feedback) != 16 or {r['group'] for r in train} & {r['group'] for r in feedback}:
        raise ValueError('Invalid partition')
    if len({r['id'] for r in rows}) != 64 or not all(grade(r,r['chosen'])['correct'] for r in rows):
        raise ValueError('Invalid format targets')
    return dict(version=VERSION, corpus_sha256=digest(rows), train_examples=48, feedback_examples=16, groups=32, training_enabled=TRAINING_ENABLED, training_performed=False, neural_mastery_verified=False, release_ready=False)
