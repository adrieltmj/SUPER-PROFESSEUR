"""Deterministic balanced pilot selection; no ML dependencies."""
import random
from collections import defaultdict, deque

SOURCES=("code_core","code_polyglot","code_advanced")
SCIENCE=("algebra","newton","cosmos","genesis","athena")
V2_SHA="dc2d69e7c8a613bbd2956ee2d4eae168c601a19443d0e3751eb91bc23a888cba"

def select(rows, steps):
    if type(steps) is not int or not 4<=steps<=240 or steps%4:
        raise ValueError("steps must be a multiple of four, at most 240")
    groups=defaultdict(list)
    seen=set()
    for r in rows:
        if r["split"]!="train" or r["id"] in seen:
            raise ValueError("invalid or duplicate training row")
        seen.add(r["id"])
        source=r["source"]
        if source not in SOURCES+SCIENCE:
            raise ValueError("unexpected source")
        groups[source].append(r)
    rng=random.Random(1412)
    queues={}
    for source in SOURCES+SCIENCE:
        group=groups[source]
        if not group:
            raise ValueError("missing source: "+source)
        group=sorted(group,key=lambda r:r["id"])
        rng.shuffle(group)
        # Interleave families, keeping each sample unique.
        families=defaultdict(deque)
        for row in group:
            families[row["family"]].append(row)
        keys=sorted(families)
        rng.shuffle(keys)
        ordered=[]
        while any(families.values()):
            for key in keys:
                if families[key]:
                    ordered.append(families[key].popleft())
        queues[source]=deque(ordered)
    result=[]
    for i in range(steps//4):
        for j,source in enumerate(SOURCES):
            if not queues[source]:
                # Fill from remaining code sources; never repeat a row.
                candidates=[s for s in SOURCES if queues[s]]
                if not candidates:
                    raise ValueError("not enough code rows")
                source=candidates[0]
            result.append(queues[source].popleft())
        source=SCIENCE[i%len(SCIENCE)]
        if not queues[source]:
            raise ValueError("not enough science rows")
        result.append(queues[source].popleft())
    if len({r["id"] for r in result})!=steps:
        raise ValueError("duplicate selection")
    return result
