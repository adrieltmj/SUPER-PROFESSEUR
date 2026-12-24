"""Recompute bounded numerical claims in the frozen ATHENA V8 candidate.

References are authored locally, not independent external scientific review.
The audit binds each checked result to the exact V8 record and checks selected
answer phrases; it is not a natural-language mathematical proof engine.
"""
from collections import deque
from fractions import Fraction as F
from itertools import product
from math import isqrt
from statistics import median
from . import athena_technology_corpus as v8

def _graph_distance():
    graph={"A":("B","C"),"B":("A","D"),"C":("A","E"),
           "D":("B","E"),"E":("C","D")}
    queue=deque([("A",0)])
    visited={"A"}
    while queue:
        node,distance=queue.popleft()
        if node=="E":
            return distance
        for neighbor in graph[node]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor,distance+1))
    raise ValueError("unreachable")


# family -> tuples(label, separately calculated result, expected, required text)
# Ratios/percentages are represented in explicit units below.
def reference_checks():
    return {
        "file-size-units": [("octets", sum([2,4,7])*1024, 13312, "13 312 octets")],
        "binary-search-bound": [("comparaisons", (32).bit_length(), 6, "6 comparaisons")],
        "graph-bfs": [("arêtes", _graph_distance(), 2, "2 arêtes")],
        "boundary-contract": [("frontières", (18-1,18,65,65+1), (17,18,65,66), "17, 18, 65, 66")],
        "scaling-baseline": [("rapport", F(168,42),4,"4 = 2²"),
                             ("exposant", next(p for p in range(8) if 2**p==168//42),2,"p = 2")],
        "class-imbalance": [("exactitude %", F(97,100)*100,97,"97 %"),
                            ("rappel rare",F(0,3),0,"rappel de cette classe est nul")],
        "confusion-categories": [("VP",40,40,"VP = 40"),("FN",50-40,10,"FN = 10"),
                                 ("FP",8,8,"FP = 8"),("VN",50-8,42,"VN = 42")],
        "linear-prediction": [("prédiction",2*4+1,9,"prédiction vaut 9"),
                              ("résidu",12-(2*4+1),3,"12 − 9 = 3")],
        "macro-micro": [("macro %",(F(90,100)+F(5,10))*50,70,"70 %"),
                       ("globale",F(95,110),F(19,22),"19/22"),
                       ("globale points arrondis",round(F(95,110)*100,2),F(8636,100),"86,36 %")],
        "calibration-reference": [("observée %",F(12,20)*100,60,"60 %"),
                                  ("écart points",F(12,20)*100-80,-20,"−20 points")],
        "lever-model": [("force N",F(12*10,30),4,"4 N")],
        "sensor-calibration": [("décalage cm",11-10,1,"1 cm"),("deuxième",21-20,1,"1 cm")],
        "planar-link-distance": [("distance cm",isqrt(3**2+4**2),5,"5 cm")],
        "coordinate-frame": [("coordonnées",tuple(a+b for a,b in zip((2,3),(5,-1))),(7,2),"(7, 2)")],
        "repeatability-variance": [("moyenne s",F(sum([6,7,11]),3),8,"8 s"),
                                   ("étendue s",max([6,7,11])-min([6,7,11]),5,"5 s")],
        "series-current": [("R Ω",4+8,12,"12 Ω"),("I A",F(6,4+8),F(1,2),"0,5 A")],
        "dc-power": [("puissance W",F(2,10)*5,1,"1 W")],
        "logic-truth-table": [("sorties vraies",tuple(x for x in product((0,1),repeat=2) if sum(x)==1),
                              ((0,1),(1,0)),"(0,1) et (1,0)")],
        "rc-time-scale": [("ms",F(2000*10,10**6)*1000,20,"20 ms"),
                          ("s",F(2000*10,10**6),F(1,50),"0,02 s")],
        "instrument-zero": [("V",F(232,100)-F(12,100),F(22,10),"2,20 V")],
        "repeat-measurement": [("moyenne V",sum([F(198,100),F(200,100),F(202,100)])/3,2,"2,00 V"),
                               ("écart max V",max(abs(x-2) for x in [F(198,100),F(200,100),F(202,100)]),F(2,100),"maximum = 0,02 V")],
        "symbol-duration": [("symboles",F(3)/F(1,4),12,"12 symboles")],
        "frequency-period": [("Hz",F(40,2),20,"20 Hz"),("s",F(2,40),F(1,20),"0,05 s")],
        "symbol-versus-bit": [("bits/s",120*2,240,"240 bits/s")],
        "moving-average": [("moyenne",F(sum([2,8,5]),3),5,"sortie est 5")],
        "bottleneck-link": [("Mbit/s",min(60,25),25,"25 Mbit/s")],
        "transmission-delay": [("ms",F(8000,2_000_000)*1000,4,"4 ms")],
        "decibel-ratio": [("dB",10*next(x for x in range(6) if 10**x==100),20,"20 dB")],
        "measurement-aggregation": [("médiane ms",median([10,12,50]),12,"12 ms"),
                                    ("moyenne ms",F(10+12+50,3),24,"24 ms")],
        "log-completeness": [("couverture %",F(80,100)*100,80,"80 %"),
                             ("manquants",100-80,20,"20 événements absents")],
        "paired-model-errors": [("A %",F(24+6,40)*100,75,"75 %"),
                                ("B %",F(24+8,40)*100,80,"80 %"),
                                ("gain points",F(8-6,40)*100,5,"5 points")],
        "context-compute": [("facteur",3**2,9,"multiplié par 9")],
        "measurement-noise": [("moyenne",F(sum([14,16,15,15]),4),15,"15 unités")],
        "reachability": [("portée cm",4+6,10,"10 cm"),("accessible",11<=4+6,False,"Non")],
        "parallel-resistance": [("Ω",1/(F(1,6)+F(1,3)),2,"2 Ω")],
        "digital-noise-margin": [("V",F(8,10)-F(3,10),F(1,2),"0,5 V")],
        "quantization-error": [("V",F(2,10)/2,F(1,10),"0,1 V")],
        "defensive-classifier-eval": [("fausse alerte %",F(5,100)*100,5,"5 %"),
                                      ("rappel %",F(20-4,20)*100,80,"80 %")],
    }


def audit():
    rows = v8.generate()
    v8.manifest(rows)
    by_family = {r["family"]:r for values in rows.values() for r in values}
    checks = reference_checks()
    if not set(checks) <= set(by_family):
        raise ValueError("unknown V8 reference")
    record_reports = []
    for family, row in sorted(by_family.items()):
        text = row["messages"][-1]["content"]
        results = []
        for label, actual, expected, phrase in checks.get(family, ()):
            passed = actual == expected and phrase in text
            results.append({"quantity":label,"computed":str(actual),"expected":str(expected),
                            "phrase":phrase,"passed":passed})
        status = ("local_checks_passed" if all(r["passed"] for r in results)
                  else "local_checks_failed") if results else "expert_review_pending"
        record_reports.append({"family":family,"id":row["id"],"checks":results,"status":status,
                               "external_reviewed":False})
    count = sum(bool(r["checks"]) for r in record_reports)
    errors = sum(not c["passed"] for r in record_reports for c in r["checks"])
    if errors:
        raise ValueError(f"{errors} local reference checks failed")
    return {"rows":len(record_reports),"locally_checked_rows":count,
            "pending_full_reference_review":len(record_reports),
            "no_numeric_oracle_rows":len(record_reports)-count,
            "checks":sum(len(r["checks"]) for r in record_reports),
            "errors":errors,"records":record_reports,"independent_reviewed":False,
            "training_authorized":False,"mastery_certified":False}
