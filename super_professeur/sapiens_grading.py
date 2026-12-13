"""Conservative normalization; never treats an unrelated answer as correct."""
import re

def grade_answer(actual,expected):
    text=actual.strip().casefold()
    target=expected.strip().casefold()
    strict=text==target
    if strict:return {"strict":True,"normalized":True}
    # Permit only a terminal punctuation mark for words, or simple numeric answers with units.
    if re.fullmatch(r"[a-z]+",target):
        normalized=text==target+"."
    elif re.fullmatch(r"-?[0-9]+",target):
        match=re.fullmatch(r"(-?[0-9]+)(?:\s+(?:meters?|metres?|m))?\.?",text)
        normalized=bool(match and int(match[1])==int(target))
    else:normalized=False
    return {"strict":False,"normalized":normalized}

def grade_task(prompt,actual,expected):
    base=grade_answer(actual,expected)
    if base["normalized"]:
        if re.fullmatch(r"-?[0-9]+",expected) and re.search(r"[a-z]",actual.casefold()) and "meters" not in prompt.casefold():
            base["normalized"]=False
        return base
    # Accept equation form only if the entire expression reproduces the requested operands and operator.
    task=re.fullmatch(r"Answer only the integer: ([0-9]+) ([+*]) ([0-9]+)",prompt)
    result=re.fullmatch(r"([0-9]+)\s*([+*])\s*([0-9]+)\s*=\s*(-?[0-9]+)\.?",actual.strip())
    if task and result:
        base["normalized"]=task.groups()==result.groups()[:3] and int(result[4])==int(expected)
    return base
