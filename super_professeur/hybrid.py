"""SAPIENS exact bilingual front-end. Recognized grammar only; no arbitrary evaluation."""
from dataclasses import dataclass
from fractions import Fraction
import re
import unicodedata
from .sapiens import Step, execute_plan, ReasoningError

NUM=r"[+-]?[0-9]{1,16}(?:\.[0-9]{1,12})?"
ATOM=r"[0-9]{1,16}(?:\.[0-9]{1,12})?"
TOKEN=re.compile(r"\s*("+ATOM+r"|[()+*/-])")
OPS={"+":"add","-":"subtract","*":"multiply","/":"divide"}
FIELDS={"add":"result","subtract":"result","multiply":"result","divide":"result"}

def normal(text):
    if not isinstance(text,str) or not text.strip() or len(text)>300:
        raise ReasoningError("Question must contain 1 to 300 characters")
    text=unicodedata.normalize("NFKC",text).casefold()
    text=text.replace("×","*").replace("÷","/").replace("−","-").replace("’","'")
    return " ".join(text.split())

@dataclass(frozen=True)
class Parsed:
    steps: tuple
    field: str
    intent: str
    # A result is stored for context only if it is a verified numeric scalar.
    numeric: bool=True

class Expression:
    def __init__(self,text):
        self.tokens=[];pos=0
        while pos<len(text):
            match=TOKEN.match(text,pos)
            if not match:raise ReasoningError("Unsupported arithmetic syntax")
            self.tokens.append(match.group(1));pos=match.end()
            if len(self.tokens)>64:raise ReasoningError("Too many expression tokens")
        self.index=0;self.steps=[]

    def peek(self):
        return self.tokens[self.index] if self.index<len(self.tokens) else None

    def pop(self):
        token=self.peek()
        if token is None:raise ReasoningError("Incomplete expression")
        self.index+=1
        return token

    def binary(self,op,a,b):
        if len(self.steps)>=12:raise ReasoningError("Expression exceeds 12 operations")
        deps=tuple(dict.fromkeys(v["$ref"].split(".")[0] for v in (a,b) if isinstance(v,dict)))
        ident="s"+str(len(self.steps)+1)
        self.steps.append(Step(ident,"arithmetic",{"operation":OPS[op],"a":a,"b":b},deps))
        return {"$ref":ident+".result"}

    def factor(self,depth):
        if depth>12:raise ReasoningError("Expression nesting exceeds bound")
        token=self.pop()
        if token in ("+","-"):
            x=self.factor(depth+1)
            return x if token=="+" else self.binary("-","0",x)
        if token=="(":
            x=self.expr(depth+1)
            if self.pop()!=")":raise ReasoningError("Unclosed parenthesis")
            return x
        if not re.fullmatch(ATOM,token):raise ReasoningError("Expected number")
        return token

    def term(self,depth):
        x=self.factor(depth)
        while self.peek() in ("*","/"):
            op=self.pop();x=self.binary(op,x,self.factor(depth))
        return x

    def expr(self,depth=0):
        x=self.term(depth)
        while self.peek() in ("+","-"):
            op=self.pop();x=self.binary(op,x,self.term(depth))
        return x

    def parse(self):
        x=self.expr()
        if self.peek() is not None:raise ReasoningError("Unexpected token")
        if isinstance(x,str):self.binary("+",x,"0")
        return Parsed(tuple(self.steps),"result","arithmetic")

def arithmetic_step(op,a,b):
    return Parsed((Step("s1","arithmetic",{"operation":op,"a":a,"b":b}),),"result","arithmetic")

def parse_question(question,previous=None):
    q=normal(question).rstrip("?!").strip()
    # Do not strip decimal dots; a final period in word prompts is handled explicitly.
    match=re.fullmatch(r"(?:calcule|calculer|calculate|compute|combien font|combien fait|what is)\s+(.+)",q)
    expr=match.group(1) if match else q
    if re.fullmatch(r"[0-9.()+*/\s-]+",expr):
        return Expression(expr.strip()).parse()
    patterns=[
      (r"(?:additionne|add) ("+NUM+r") (?:et|and|to) ("+NUM+r")","add"),
      (r"(?:multiplie|multiply) ("+NUM+r") (?:par|by|and) ("+NUM+r")","multiply"),
      (r"(?:divise|divide) ("+NUM+r") (?:par|by) ("+NUM+r")","divide"),
      (r"(?:soustrais|subtract) ("+NUM+r") (?:de|from) ("+NUM+r")","subtract"),
    ]
    for pattern,op in patterns:
        m=re.fullmatch(pattern+r"\.?",q)
        if m:
            a,b=m.groups()
            return arithmetic_step(op,b,a) if op=="subtract" else arithmetic_step(op,a,b)
    m=re.fullmatch(r"(?:puis |then )?(additionne|ajoute|add|multiplie par|multiply by|divise par|divide by|soustrais|subtract) ("+NUM+r") (au résultat précédent|du résultat précédent|the previous result|from the previous result|to the previous result)",q)
    if m:
        if previous is None:raise ReasoningError("Previous numeric result required")
        op={"additionne":"add","ajoute":"add","add":"add","multiplie par":"multiply","multiply by":"multiply","divise par":"divide","divide by":"divide","soustrais":"subtract","subtract":"subtract"}[m[1]]
        allowed_suffixes={"add":{"au résultat précédent","to the previous result"},
                          "subtract":{"du résultat précédent","from the previous result"},
                          "multiply":{"the previous result"},"divide":{"the previous result"}}
        if m[3] not in allowed_suffixes[op]:
            raise ReasoningError("Ambiguous follow-up operation")
        return arithmetic_step(op,previous,m[2])
    m=re.fullmatch(r"(?:puis|then) (?:multiplie|multiply|divise|divide) (?:le résultat|the result) (?:par|by) ("+NUM+r")",q)
    if m:
        if previous is None:raise ReasoningError("Previous numeric result required")
        return arithmetic_step("multiply" if "multiplie" in q or "multiply" in q else "divide",previous,m[1])
    # Coefficients must be explicit; no implicit symbolic manipulation.
    m=re.fullmatch(r"(?:résous|resous|solve) ("+NUM+r")\s*\*?\s*x\s*([+-])\s*("+ATOM+r")\s*=\s*("+NUM+r")",q)
    if m:
        a,sign,b,c=m.groups()
        return Parsed((Step("s1","linear",{"a":a,"b":("-" if sign=="-" else "")+b,"c":c}),),"solution","linear")
    m=re.fullmatch(r"(?:moyenne de|mean of|average of) (.+)",q)
    if m:
        values=re.split(r"\s*[,;]\s*",m[1])
        if not all(re.fullmatch(NUM,x) for x in values):raise ReasoningError("Use comma or semicolon separated numeric values")
        return Parsed((Step("s1","statistics",{"values":values}),),"mean","statistics")
    # Explicit units and conventional SI quantities only.
    m=re.fullmatch(r"(?:distance à|distance a|distance at|travel at) ("+NUM+r") m/s (?:pendant|for) ("+NUM+r") (?:s|secondes|seconds)",q)
    if m:
        if Fraction(m[1])<0 or Fraction(m[2])<0:
            raise ReasoningError("Distance requires nonnegative speed and duration")
        return Parsed((Step("s1","science",{"protocol":"constant-acceleration-v1","inputs":{"velocity":m[1],"acceleration":"0","seconds":m[2]}}),),"results.displacement_m","physics_distance")
    m=re.fullmatch(r"(?:énergie cinétique|energie cinetique|kinetic energy) (?:de|of) ("+NUM+r") kg (?:à|a|at) ("+NUM+r") m/s",q)
    if m:
        return Parsed((Step("s1","science",{"protocol":"kinetic-energy-v1","inputs":{"mass":m[1],"velocity":m[2]}}),),"results.energy_J","physics_energy")
    m=re.fullmatch(r"(?:si|if) ([a-z]) (?:implique|implies) ([a-z]) (?:et|and) ([a-z]) (?:est vrai|is true)[,.]? (?:est-ce que|must) ([a-z]) (?:est vrai|be true)",q)
    if m and m[1]!=m[2] and m[3] in (m[1],m[2]) and m[4] in (m[1],m[2]):
        return Parsed((Step("s1","logic",{"premises":[["implies",m[1],m[2]],m[3]],"conclusion":m[4]}),),"entailed","logic",False)
    return None

def answer_question(question,knowledge,previous=None):
    try:
        from .sapiens_semantic import sequence
        from .sapiens_word_math import parse_word_problem
        parsed=sequence(question) or parse_question(question,previous) or parse_word_problem(question)
    except ReasoningError as exc:
        return {"status":"clarification_required","reason":str(exc),"verified":False,"answer":None}
    if parsed is None:
        return {"status":"unsupported_question","verified":False,"answer":None,
                "reason":"Question hors de la grammaire contrôlée. Reformulez ou demandez un brouillon neuronal séparé."}
    plan=execute_plan(parsed.steps,knowledge)
    out=plan["steps"][-1]["output"]
    value=out
    for part in parsed.field.split("."):
        value=value.get(part) if isinstance(value,dict) else None
    if plan["status"]!="completed" or value is None:
        return {"status":"calculation_unresolved","verified":False,"answer":None,"intent":parsed.intent,"trace":plan["steps"]}
    return {"status":"solved","verified":True,"verification_scope":"recognized mathematical or logical model only",
            "answer":value,"numeric":parsed.numeric,"intent":parsed.intent,"trace":plan["steps"],
            "general_intelligence_certified":False,"physical_validation":False,
            "independent_computational_checks":all(s["verification"]["status"]=="verified" for s in plan["steps"])}
