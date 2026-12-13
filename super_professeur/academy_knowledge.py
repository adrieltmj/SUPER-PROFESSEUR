"""Bounded, editorial concept map over the current curated corpus.

Links are suggested learning paths, not discovered causal relationships.
No new corpus content, retrieval ranking or SAPIENS training is introduced.
"""
LINKS = (
    ("math-equations", "math-proportions", "Comparaison de relations algébriques"),
    ("math-proportions", "math-derivative", "Du rapport constant au taux local"),
    ("math-proportions", "physics-speed", "Rapport distance et durée"),
    ("math-derivative", "physics-speed", "Variation de position et vitesse"),
    ("physics-speed", "physics-force", "Cinématique et dynamique"),
    ("physics-force", "physics-energy", "Forces, travail et énergie"),
    ("physics-energy", "science-method", "Modèle mathématique et validation physique"),
    ("python-variables", "python-functions", "Valeurs et paramètres"),
    ("python-variables", "python-loops", "État et itération"),
    ("python-functions", "python-loops", "Structuration des programmes"),
    ("python-functions", "science-method", "Calcul reproductible"),
)
MAX_NODES = 60

def concept_map(knowledge, domain=None):
    docs = [d for d in knowledge.latest() if d.status == "curated_reference"]
    selected = sorted((d for d in docs if not domain or d.domain == domain),
                      key=lambda d: (d.domain, d.title, d.id))
    visible = selected[:MAX_NODES]
    ids = {d.id for d in visible}
    return {
        "scope": "local_curated_corpus",
        "relation_scope": "editorial_learning_suggestions_not_scientific_proofs",
        "independently_validated": False,
        "domains": sorted({d.domain for d in docs}),
        "total": len(selected),
        "truncated": len(selected) > MAX_NODES,
        "nodes": [{"id": d.id, "title": d.title, "domain": d.domain,
                   "revision": d.revision, "sha256": d.digest} for d in visible],
        "edges": [{"source": a, "target": b, "label": label, "type": "editorial_suggestion"}
                  for a, b, label in LINKS if a in ids and b in ids],
    }


def concept_detail(knowledge, ident):
    docs = {d.id: d for d in knowledge.latest() if d.status == "curated_reference"}
    if ident not in docs:
        raise LookupError("Concept unavailable")
    related = []
    for a, b, label in LINKS:
        other = b if a == ident else a if b == ident else None
        if other in docs:
            related.append({"id": other, "title": docs[other].title,
                            "label": label, "type": "editorial_suggestion"})
    return {"document": docs[ident].public(), "related": related,
            "independently_validated": False}
