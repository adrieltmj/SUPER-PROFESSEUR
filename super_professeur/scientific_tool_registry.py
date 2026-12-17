"""Typed scientific tool registry. No arbitrary code, shell, or implicit network calls."""
from dataclasses import dataclass, asdict
import hashlib
import json
import time
from . import scientific_numerics as numerics
from . import scientific_expert as expert
from . import scientific_research_pro as pro
from . import scientific_discovery_lab as lab
from . import genesis_symbolic_selection as selection
from . import scientific_veritas as veritas
from . import scientific_knowledge as knowledge
from . import scientific_athena_learning as athena
from .logos_scientific_intelligence import Hypothesis, compare_polynomials, compare_observations, simulate_decay
from .genesis_advanced_discovery import discover, reproduce
from .prometheus_research_foundation import search_publications, research_plan, compare_evidence

@dataclass(frozen=True)
class Tool:
    ident: str
    engine: str
    label: str
    category: str
    required: tuple
    optional: tuple
    network: bool=False

TOOLS=(
    Tool("newton.identity","NEWTON","Identité polynomiale exacte","mathematics",("left","right"),("lower","upper")),
    Tool("veritas.observations","VERITAS","Vérification des observations","verification",("coefficients","observations"),()),
    Tool("cosmos.decay","COSMOS","Simulation de décroissance","simulation",("rate","initial"),("duration","steps")),
    Tool("genesis.discover","GENESIS","Découverte de modèle polynomial","discovery",("training","holdout"),("max_degree",)),
    Tool("veritas.reproduce","VERITAS","Reproduction numérique","verification",("coefficients","observations"),()),
    Tool("prometheus.search","PROMETHEUS","Recherche bibliographique Crossref","literature",("query",),("limit",),True),
    Tool("veritas.compare","VERITAS","Comparaison de résultats codés","verification",("claims",),()),
    Tool("prometheus.plan","PROMETHEUS","Programme de recherche","planning",("question","publications"),("evidence",)),
    Tool("newton.derivative","NEWTON","Dérivation polynomiale","mathematics",("coefficients",),()),
    Tool("newton.linear_solve","NEWTON","Système linéaire","mathematics",("matrix","vector"),()),
    Tool("cosmos.oscillator","COSMOS","Oscillateur harmonique","simulation",("frequency","initial_position","initial_velocity"),("duration",)),
    Tool("veritas.entailment","VERITAS","Conséquence logique","verification",("variables","implications","facts","target"),()),
    Tool("newton.regression","NEWTON","Régression linéaire","statistics",("x","y"),()),
    Tool("newton.optimize","NEWTON","Optimisation quadratique","optimization",("target",),("trials","seed")),
    Tool("cosmos.parallax","COSMOS","Distance par parallaxe","astronomy",("parallax_mas",),()),
    Tool("newton.units","NEWTON","Conversion dimensionnelle","measurement",("value","source","target"),()),
    Tool("newton.shortest_path","NEWTON","Plus court chemin pondéré","graphs",("edges","source","target"),()),
    Tool("genesis.predict","GENESIS","Régression prédictive Ridge","prediction",("training","holdout"),()),
    Tool("newton.constrained_allocation","NEWTON","Allocation sous contraintes","optimization",("target","total"),()),
    Tool("veritas.uncertainty","VERITAS","Propagation des incertitudes","measurement",("a","a_std","b","b_std"),()),
    Tool("newton.bayesian","NEWTON","Inférence bêta-binomiale","statistics",("successes","trials"),("alpha","beta")),
    Tool("newton.precision_sqrt","NEWTON","Racine de haute précision","mathematics",("value",),("digits",)),
    Tool("genesis.dynamics","GENESIS","Identification dynamique parcimonieuse","discovery",("states","derivatives","holdout"),("threshold",)),
    Tool("cosmos.ideal_gas","COSMOS","Thermodynamique de air ideal","physics",("temperature","pressure"),()),
    Tool("cosmos.harmonic_energy","COSMOS","Energie potentielle harmonique","simulation",("displacement","stiffness"),()),
    Tool("cosmos.diffusion","COSMOS","Diffusion stationnaire 1D","simulation",("left","right"),("cells",)),
    Tool("genesis.select_models","GENESIS","Sélection et réfutation de modèles symboliques","discovery",("training","validation","challenge"),("tolerance",)),
    Tool("veritas.dimensions","VERITAS","Cohérence dimensionnelle","verification",("terms","expected"),()),
    Tool("veritas.conservation","VERITAS","Bilan de conservation","verification",("initial","final","inputs","outputs"),("absolute_tolerance",)),
    Tool("veritas.measurement","VERITAS","Compatibilité des mesures","verification",("observed","predicted","observed_std","predicted_std"),("sigma_limit",)),
    Tool("veritas.contradictions","VERITAS","Contradictions entre prédictions","verification",("predictions",),("absolute_tolerance",)),
    Tool("veritas.replication","VERITAS","Vérification de reproduction","verification",("predictions","observations","absolute_tolerance"),()),
    Tool("prometheus.openalex","PROMETHEUS","Recherche OpenAlex","literature",("query",),("limit",),True),
    Tool("prometheus.arxiv","PROMETHEUS","Recherche arXiv","literature",("query",),("limit",),True),
    Tool("prometheus.map","PROMETHEUS","Cartographie des références","literature",("records",),()),
    Tool("athena.stage","ATHENA","Préparation contrôlée des connaissances","knowledge",("record","claim","evidence","rights_reference"),()),
    Tool("athena.classify","ATHENA","Classification des connaissances","knowledge",("text",),()),
    Tool("athena.deduplicate","ATHENA","Détection des doublons textuels","knowledge",("records",),()),
    Tool("athena.evidence","ATHENA","Complétude des preuves","knowledge",("evidence",),()),
    Tool("athena.path","ATHENA","Parcours pédagogique","knowledge",("topics",),()),
    Tool("athena.consolidate","ATHENA","Manifest de consolidation","knowledge",("candidates",),()),
)

NUMERIC_TOOLS={"newton.derivative":numerics.polynomial_derivative,"newton.linear_solve":numerics.linear_solve,"cosmos.oscillator":numerics.oscillator,"veritas.entailment":numerics.entailment,"newton.regression":numerics.regression}

NUMERIC_TOOLS.update({"newton.optimize":expert.optimize_quadratic,"cosmos.parallax":expert.astronomical_distance,"newton.units":expert.convert_units,"newton.shortest_path":expert.shortest_path,"genesis.predict":expert.predictive_regression})

NUMERIC_TOOLS.update({"newton.constrained_allocation":pro.constrained_allocation,"veritas.uncertainty":pro.product_uncertainty,"newton.bayesian":pro.beta_posterior,"newton.precision_sqrt":pro.high_precision_sqrt})

NUMERIC_TOOLS.update({"genesis.dynamics":lab.sparse_dynamics,"cosmos.ideal_gas":lab.ideal_gas,"cosmos.harmonic_energy":lab.harmonic_energy,"cosmos.diffusion":lab.diffusion_steady})

NUMERIC_TOOLS["genesis.select_models"]=selection.select_models

NUMERIC_TOOLS.update({"veritas.dimensions":veritas.dimensional_check,"veritas.conservation":veritas.conservation_balance,"veritas.measurement":veritas.measurement_consistency,"veritas.contradictions":veritas.contradiction_check,"veritas.replication":veritas.replication_check})

NUMERIC_TOOLS.update({"athena.classify":athena.classify_knowledge,"athena.deduplicate":athena.deduplicate_knowledge,"athena.evidence":athena.evidence_check,"athena.path":athena.learning_path,"athena.consolidate":athena.consolidate_candidates})

def catalog():
    return [asdict(t) for t in TOOLS]

def _canonical(value):
    raw=json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))
    if len(raw.encode())>2_000_000:
        raise ValueError("payload exceeds limit")
    return raw

def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()

def execute(ident,arguments,*,allow_network=False):
    tools={t.ident:t for t in TOOLS}
    if ident not in tools:
        raise ValueError("unknown scientific tool")
    spec=tools[ident]
    if spec.network and allow_network is not True:
        raise PermissionError("network permission required")
    if not isinstance(arguments,dict) or not set(spec.required)<=arguments.keys() or not arguments.keys()<=set(spec.required+spec.optional):
        raise ValueError("invalid tool arguments")
    fingerprint=_digest(arguments)
    a=dict(arguments)
    started=time.monotonic()
    if ident=="newton.identity":
        left=Hypothesis("left",tuple(a.pop("left")))
        right=Hypothesis("right",tuple(a.pop("right")))
        result=compare_polynomials(left,right,**a)
    elif ident=="veritas.observations":
        result=compare_observations(Hypothesis("candidate",tuple(a["coefficients"])),a["observations"])
    elif ident=="cosmos.decay":
        result=simulate_decay(**a)
    elif ident=="genesis.discover":
        result=discover(**a)
    elif ident=="veritas.reproduce":
        result=reproduce(**a)
    elif ident=="prometheus.search":
        result=search_publications(**a,allow_network=True)
    elif ident=="veritas.compare":
        result=compare_evidence(**a)
    elif ident=="prometheus.plan":
        result=research_plan(**a)
    elif ident=="prometheus.openalex":
        result=knowledge.search_openalex(**a,allow_network=True)
    elif ident=="prometheus.arxiv":
        result=knowledge.search_arxiv(**a,allow_network=True)
    elif ident=="prometheus.map":
        result=knowledge.knowledge_map(**a)
    elif ident=="athena.stage":
        result=knowledge.stage_knowledge(**a)
    elif ident in NUMERIC_TOOLS:
        result=NUMERIC_TOOLS[ident](**a)
    else:
        raise RuntimeError("unbound tool")
    return {"tool":ident,"engine":spec.engine,"input_sha256":fingerprint,
        "output_sha256":_digest(result),"result":result,
        "elapsed_seconds":round(time.monotonic()-started,6),
        "scientific_claim_certified":False,"training_authorized":False}
