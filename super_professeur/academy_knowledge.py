"""Bounded, editorial concept map over the current curated corpus.

Links are suggested learning paths, not discovered causal relationships.
These are editorial links, not automatic discovery or SAPIENS training.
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
    ("math-exponential", "math-proportions", "Parcours pédagogique associé"),
    ("math-logarithm", "math-exponential", "Parcours pédagogique associé"),
    ("math-limit", "math-derivative", "Parcours pédagogique associé"),
    ("math-integral", "math-derivative", "Parcours pédagogique associé"),
    ("physics-momentum", "physics-force", "Parcours pédagogique associé"),
    ("physics-gravitation", "physics-force", "Parcours pédagogique associé"),
    ("physics-current", "physics-energy", "Parcours pédagogique associé"),
    ("physics-waves", "physics-speed", "Parcours pédagogique associé"),
    ("python-lists", "python-variables", "Parcours pédagogique associé"),
    ("python-dictionaries", "python-lists", "Parcours pédagogique associé"),
    ("python-exceptions", "python-functions", "Parcours pédagogique associé"),
    ("python-modules", "python-functions", "Parcours pédagogique associé"),
    ("research-controls", "science-method", "Parcours pédagogique associé"),
    ("research-reproducibility", "science-method", "Parcours pédagogique associé"),
    ("research-uncertainty", "science-method", "Parcours pédagogique associé"),
    ("research-confounding", "research-controls", "Parcours pédagogique associé"),
    ("stats-sampling", "research-controls", "Parcours pédagogique associé"),
    ("stats-probability", "stats-sampling", "Parcours pédagogique associé"),
    ("stats-mean", "stats-sampling", "Parcours pédagogique associé"),
    ("stats-confidence", "stats-sampling", "Parcours pédagogique associé"),
    ("chem-atom", "physics-current", "Parcours pédagogique associé"),
    ("chem-bond", "chem-atom", "Parcours pédagogique associé"),
    ("chem-mole", "math-proportions", "Parcours pédagogique associé"),
    ("chem-equilibrium", "chem-bond", "Parcours pédagogique associé"),
    ("bio-cell", "science-method", "Parcours pédagogique associé"),
    ("bio-dna", "bio-cell", "Parcours pédagogique associé"),
    ("bio-evolution", "bio-dna", "Parcours pédagogique associé"),
    ("bio-photosynthesis", "bio-cell", "Parcours pédagogique associé"),
    ("astro-orbits", "physics-gravitation", "Parcours pédagogique associé"),
    ("astro-stars", "chem-atom", "Parcours pédagogique associé"),
    ("astro-galaxies", "astro-stars", "Parcours pédagogique associé"),
    ("astro-spectra", "physics-waves", "Parcours pédagogique associé"),
    ("math-chain", "math-derivative", "Approfondissement pédagogique"),
    ("math-optimization", "math-chain", "Approfondissement pédagogique"),
    ("math-trig-derivative", "math-chain", "Approfondissement pédagogique"),
    ("physics-torque", "physics-force", "Approfondissement pédagogique"),
    ("physics-angular-momentum", "physics-torque", "Approfondissement pédagogique"),
    ("physics-pressure", "physics-force", "Approfondissement pédagogique"),
    ("python-classes", "python-functions", "Approfondissement pédagogique"),
    ("python-iterators", "python-loops", "Approfondissement pédagogique"),
    ("python-generators", "python-iterators", "Approfondissement pédagogique"),
    ("research-preregistration", "research-reproducibility", "Approfondissement pédagogique"),
    ("research-transparency", "research-reproducibility", "Approfondissement pédagogique"),
    ("research-replication-design", "science-method", "Approfondissement pédagogique"),
    ("stats-independence", "stats-probability", "Approfondissement pédagogique"),
    ("stats-variance", "stats-mean", "Approfondissement pédagogique"),
    ("stats-pvalue", "stats-confidence", "Approfondissement pédagogique"),
    ("chem-ph", "math-logarithm", "Approfondissement pédagogique"),
    ("chem-acid-base", "chem-equilibrium", "Approfondissement pédagogique"),
    ("chem-kinetics", "chem-equilibrium", "Approfondissement pédagogique"),
    ("bio-meiosis", "bio-dna", "Approfondissement pédagogique"),
    ("bio-atp", "bio-cell", "Approfondissement pédagogique"),
    ("bio-trophic", "bio-photosynthesis", "Approfondissement pédagogique"),
    ("astro-parallax", "astro-orbits", "Approfondissement pédagogique"),
    ("astro-redshift", "astro-spectra", "Approfondissement pédagogique"),
    ("astro-exoplanet", "astro-orbits", "Approfondissement pédagogique"),
)
MAX_NODES = 100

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
