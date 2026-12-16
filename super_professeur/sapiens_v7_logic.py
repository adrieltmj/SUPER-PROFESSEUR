"""Bilingual operation-selection rehearsal; never executes a model."""
import ast
import hashlib
import json
import re
from collections import Counter

VERSION = 'v7-logic-1'
TRAINING_ENABLED = False
OPS = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/'}
# Explicit roles isolate operation choice from extraction and arithmetic.
TASKS = (
    ('flow', ('rate','duration'), ('débit','durée'), 'delivered volume', 'volume livré', 'A*B'),
    ('inventory', ('initial','added','removed'), ('initial','ajout','retrait'), 'remaining stock', 'stock restant', 'A+B-C'),
    ('revenue', ('quantity','unit price','fee'), ('quantité','prix unitaire','frais'), 'net revenue', 'recette nette', 'A*B-C'),
    ('capacity', ('containers','slots per container','occupied slots'), ('contenants','places par contenant','places occupées'), 'free slots', 'places libres', 'A*B-C'),
    ('percentage', ('total mass','percentage'), ('masse totale','pourcentage'), 'component mass', 'masse du composant', 'A*B/100'),
    ('weighted_mean', ('count A','mass A','count B','mass B'), ('nombre A','masse A','nombre B','masse B'), 'weighted mean mass', 'masse moyenne pondérée', '(A*B+C*D)/(A+C)'),
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def parse(expr, allow_percent):
    if not isinstance(expr,str) or len(expr)>160 or not re.fullmatch(r'(?:N[1-9][0-9]?|100|[01]|[()+*/ \t-])+',expr):
        raise ValueError('Invalid expression')
    refs = set()
    def visit(node, depth=0):
        if depth>12:
            raise ValueError('Expression too deep')
        if isinstance(node,ast.Name) and re.fullmatch(r'N[1-9][0-9]?',node.id):
            refs.add(node.id); return ('ref',node.id)
        if isinstance(node,ast.Constant) and type(node.value) is int and node.value in ((0,1,100) if allow_percent else (0,1)):
            return ('const',node.value)
        if isinstance(node,ast.BinOp) and type(node.op) in OPS:
            op=OPS[type(node.op)]; left,right=visit(node.left,depth+1),visit(node.right,depth+1)
            if op in ('+','*'):
                left,right=sorted((left,right),key=repr)
            return (op,left,right)
        raise ValueError('Unsupported syntax')
    try:
        tree=visit(ast.parse(expr.strip(),mode='eval').body)
    except (SyntaxError,RecursionError) as exc:
        raise ValueError('Invalid syntax') from exc
    if not refs:
        raise ValueError('Missing references')
    return tree,refs


def grade(row, output):
    result=dict(format_correct=False,syntax_valid=False,references_correct=False,operation_correct=False,correct=False)
    if not isinstance(output,str) or len(output)>180 or not output.strip().startswith('EXPR: ') or len(output.strip().splitlines())!=1:
        return result
    result['format_correct']=True
    try:
        tree,refs=parse(output.strip()[6:],row['allow_percent'])
    except ValueError:
        return result
    result['syntax_valid']=True
    result['references_correct']=refs==set(row['labels'])
    result['operation_correct']=tree==parse(row['expression'],row['allow_percent'])[0]
    result['correct']=result['references_correct'] and result['operation_correct']
    return result


def corpus():
    rows=[]
    for family,en_roles,fr_roles,en_goal,fr_goal,formula in TASKS:
        for i in range(8):
            values=(19+i,3+i,2+i,7+i)
            for lang in ('en','fr'):
                roles=en_roles if lang=='en' else fr_roles
                for variant in (0,1):
                    order=list(range(len(roles)))
                    if variant: order.reverse()
                    mapping={chr(65+k):f'N{j+1}' for j,k in enumerate(order)}
                    expr=re.sub('[ABCD]',lambda m:mapping[m[0]],formula)
                    instruction='Choose the operation, not the numerical result. Return one line EXPR: expression.' if lang=='en' else 'Choisis les opérations, sans calculer le résultat. Renvoie une ligne EXPR: expression.'
                    goal=en_goal if lang=='en' else fr_goal
                    facts='; '.join(f'N{j+1} = {roles[k]}: {values[k]}' for j,k in enumerate(order))
                    row=dict(version=VERSION,family=family,language=lang,variant=variant,group=digest([VERSION,family,i]),split='feedback' if i in (2,6) else 'train',labels=list(mapping.values()),allow_percent=family=='percentage',expression=expr,prompt=f'{instruction} Objectif/Goal: {goal}. {facts}',chosen='EXPR: '+expr)
                    row['id']=digest(row); rows.append(row)
    return rows


def audit():
    rows=corpus(); train=[r for r in rows if r['split']=='train']; feedback=[r for r in rows if r['split']=='feedback']
    if (len(rows),len(train),len(feedback))!=(192,144,48) or {r['group'] for r in train}&{r['group'] for r in feedback}:
        raise ValueError('Invalid partition')
    if len({r['id'] for r in rows})!=192 or len({r['prompt'] for r in rows})!=192 or set(Counter(r['group'] for r in rows).values())!={4} or not all(grade(r,r['chosen'])['correct'] for r in rows):
        raise ValueError('Invalid targets or coverage')
    return dict(version=VERSION,corpus_sha256=digest(rows),train_examples=144,feedback_examples=48,groups=48,training_enabled=TRAINING_ENABLED,training_performed=False,neural_mastery_verified=False,independent_qualification=False)
