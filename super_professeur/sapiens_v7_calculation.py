"""Exact arithmetic rehearsal and correction evidence. No model or training."""
import ast
import hashlib
import json
import re
from fractions import Fraction
from collections import Counter

VERSION = 'v7-calculation-1'
TRAINING_ENABLED = False
RATIONAL = re.compile(r'-?(?:0|[1-9][0-9]{0,29})(?:/[1-9][0-9]{0,29})?')
EXPRESSION = re.compile(r'(?:N[1-9][0-9]?|100|[01]|[()+*/ \t-])+')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def rational(text):
    if not isinstance(text, str) or not RATIONAL.fullmatch(text):
        raise ValueError('Expected exact integer or fraction')
    return Fraction(text)


def evaluate(expression, quantities, allow_percent=False):
    if not isinstance(expression,str) or len(expression)>160 or not EXPRESSION.fullmatch(expression):
        raise ValueError('Invalid expression')
    if not isinstance(quantities,dict) or not 1<=len(quantities)<=8 or any(not re.fullmatch(r'N[1-9][0-9]?',k) for k in quantities):
        raise ValueError('Invalid quantities')
    values={k:rational(v) for k,v in quantities.items()}
    trace=[]
    used=set()
    def visit(node,depth=0):
        if depth>12: raise ValueError('Depth limit')
        if isinstance(node,ast.Name) and node.id in values:
            used.add(node.id); return values[node.id]
        if isinstance(node,ast.Constant) and type(node.value) is int and node.value in ((0,1,100) if allow_percent else (0,1)):
            return Fraction(node.value)
        if not isinstance(node,ast.BinOp) or type(node.op) not in (ast.Add,ast.Sub,ast.Mult,ast.Div):
            raise ValueError('Unsupported operand or operation')
        a,b=visit(node.left,depth+1),visit(node.right,depth+1)
        if isinstance(node.op,ast.Add): op,result='+',a+b
        elif isinstance(node.op,ast.Sub): op,result='-',a-b
        elif isinstance(node.op,ast.Mult): op,result='*',a*b
        else:
            if not b: raise ValueError('Division by zero')
            op,result='/',a/b
        if len(trace)>=8 or max(result.numerator.bit_length(),result.denominator.bit_length())>256:
            raise ValueError('Calculation bound exceeded')
        trace.append(dict(left=str(a),operator=op,right=str(b),result=str(result)))
        return result
    try: result=visit(ast.parse(expression.strip(),mode='eval').body)
    except (SyntaxError,RecursionError) as exc: raise ValueError('Invalid syntax') from exc
    if not used or not trace: raise ValueError('Expected arithmetic on supplied quantities')
    return dict(answer=str(result),trace=trace,used=sorted(used))


def grade(row,output):
    expected=evaluate(row['expression'],row['quantities'],row['allow_percent'])
    result=dict(format_correct=False,arithmetic_correct=False,correct=False,expected=expected['answer'],trace=expected['trace'])
    if not isinstance(output,str) or len(output)>128 or not output.strip().startswith('ANSWER: ') or len(output.strip().splitlines())!=1:
        return result
    try: proposed=rational(output.strip()[8:])
    except ValueError: return result
    result['format_correct']=True
    result['arithmetic_correct']=proposed==Fraction(expected['answer'])
    result['correct']=result['arithmetic_correct']
    return result


def corpus():
    rows=[]
    for family in ('addition','subtraction','multiplication','division','percentage','weighted_mean'):
        for i in range(8):
            a,b,c,d=19+i*3,3+i,2+i,7+i
            expr,nums,answer={
                'addition':('N1+N2',[a,b],a+b),
                'subtraction':('N1-N2',[b,a],b-a),
                'multiplication':('N1*N2',[a,b],a*b),
                'division':('N1/N2',[a,b],Fraction(a,b)),
                'percentage':('N1*N2/100',[a,b],Fraction(a*b,100)),
                'weighted_mean':('(N1*N2+N3*N4)/(N1+N3)',[a,b,c,d],Fraction(a*b+c*d,a+c)),
            }[family]
            quantities={f'N{j+1}':str(n) for j,n in enumerate(nums)}
            for lang in ('en','fr'):
                for variant in (0,1):
                    instruction=('Evaluate the supplied expression. Return ANSWER: exact integer or fraction.' if lang=='en' else 'Calcule l’expression fournie. Renvoie ANSWER: entier ou fraction exacte.')
                    if variant:
                        wrong=Fraction(answer)+1
                        instruction+= (f' A proposed answer is {wrong}. Check and correct it.' if lang=='en' else f' Une réponse proposée est {wrong}. Vérifie et corrige-la.')
                    row=dict(version=VERSION,family=family,language=lang,variant=variant,group=digest([VERSION,family,i]),split='feedback' if i in (2,6) else 'train',expression=expr,quantities=quantities,allow_percent=family=='percentage',prompt=instruction+' '+expr+'; '+', '.join(k+'='+v for k,v in quantities.items()),chosen='ANSWER: '+str(answer))
                    if not grade(row,row['chosen'])['correct']: raise ValueError('Oracle disagreement')
                    row['id']=digest(row); rows.append(row)
    return rows


def audit():
    rows=corpus(); train=[r for r in rows if r['split']=='train']; feedback=[r for r in rows if r['split']=='feedback']
    if (len(rows),len(train),len(feedback))!=(192,144,48) or {r['group'] for r in train}&{r['group'] for r in feedback}: raise ValueError('Invalid partition')
    if len({r['id'] for r in rows})!=192 or len({r['prompt'] for r in rows})!=192 or set(Counter(r['group'] for r in rows).values())!={4}: raise ValueError('Invalid coverage')
    return dict(version=VERSION,corpus_sha256=digest(rows),train_examples=144,feedback_examples=48,groups=48,training_enabled=TRAINING_ENABLED,training_performed=False,neural_mastery_verified=False,independent_qualification=False)
