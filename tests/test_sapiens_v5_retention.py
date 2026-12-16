import pytest
from collections import Counter
from super_professeur.sapiens_v5_retention import anchors,anchor_pairs,validate,reserved_prompts,COUNTS
from super_professeur.sapiens_v4_balanced import normalize

def test_balanced_anchor_bank():
    sources=anchors()
    assert {k:len(v) for k,v in sources.items()}==COUNTS
    rows=[r for group in sources.values() for r in group]
    assert len({r["id"] for r in rows})==368
    assert not ({normalize(r["prompt"]) for r in rows}&reserved_prompts())
    assert set(Counter(r["group"] for r in sources["v3"]).values())=={3}

def test_protected_pairs():
    pairs=anchor_pairs()
    report=validate(pairs)
    assert report["anchors_per_batch"]==2 and report["protected_batches"]==184
    assert all(a["source"]!=b["source"] for a,b in pairs)
    assert len({r["source"] for pair in pairs[:2] for r in pair})==4
    pairs[0][0]["id"]="bad"
    with pytest.raises(ValueError):validate(pairs)
    assert validate(anchor_pairs())==report
