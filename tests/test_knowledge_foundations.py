from dataclasses import replace
import pytest
from super_professeur.knowledge import Knowledge, SEEDS
from super_professeur.knowledge_foundations import ROWS
from super_professeur.storage import Store
from super_professeur.academy_knowledge import LINKS
from super_professeur.intelligence import teach

@pytest.fixture
def corpus(tmp_path):
    store=Store(str(tmp_path/"expanded.sqlite3"))
    store.initialize()
    knowledge=Knowledge(store)
    knowledge.initialize()
    return knowledge

def test_expanded_catalog(corpus):
    docs=corpus.latest()
    assert len(ROWS)==32 and len(docs)==206
    assert len({d.id for d in docs})==206
    assert len({d.domain for d in docs})==27
    assert all(d.source.startswith("https://") and len(d.digest)==64 for d in docs)
    assert len(LINKS)==207
    ids={d.id for d in docs}
    assert all(a in ids and b in ids for a,b,_ in LINKS)

@pytest.mark.parametrize("query,domain,expected",[
    ("logarithme","mathématiques","math-logarithm"),
    ("gravitation newtonienne","physique","physics-gravitation"),
    ("dictionnaires Python","informatique","python-dictionaries"),
    ("reproductibilité réplication","recherche","research-reproducibility"),
    ("intervalle de confiance","statistiques","stats-confidence"),
    ("mole quantité matière","chimie","chem-mole"),
    ("photosynthèse","biologie","bio-photosynthesis"),
    ("orbites lois Kepler","astronomie","astro-orbits"),
])
def test_new_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    result=teach(corpus,query,domain)
    assert result["references"][0]["id"]==expected
    assert result["references"][0]["sha256"]
    assert result["mastery"]=="not_yet_verified"

def test_migration_preserves_editorial_rejection(corpus):
    doc=next(d for d in SEEDS if d.id=="math-logarithm")
    corpus.add([replace(doc,revision=2,status="rejected")])
    corpus.initialize()
    assert len(corpus.latest())==206
    assert not any(d.id==doc.id for d in corpus.search("logarithme"))
    assert next(d for d in corpus.latest() if d.id==doc.id).revision==2


@pytest.mark.parametrize("query,domain,expected",[
    ("fonctions composées", "mathématiques", "math-chain"),
    ("moment cinétique", "physique", "physics-angular-momentum"),
    ("générateurs yield", "informatique", "python-generators"),
    ("plan analyse préalable", "recherche", "research-preregistration"),
    ("valeur p test hypothèse", "statistiques", "stats-pvalue"),
    ("pH acidité", "chimie", "chem-ph"),
    ("méiose", "biologie", "bio-meiosis"),
    ("parallaxe stellaire", "astronomie", "astro-parallax"),
])
def test_advanced_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    answer=teach(corpus,query,domain)
    assert answer["references"][0]["id"]==expected
    assert answer["mastery"]=="not_yet_verified"


@pytest.mark.parametrize("query,domain,expected",[
    ("accroissements finis", "mathématiques", "math-mean-value"),
    ("entropie thermodynamique", "physique", "physics-entropy"),
    ("tuples immutabilité", "informatique", "python-tuples"),
    ("biais publication résultats négatifs", "recherche", "research-negative-results"),
    ("erreur quadratique moyenne", "statistiques", "stats-error-metric"),
    ("pile galvanique énergie chimique", "chimie", "chem-galvanic"),
    ("réplication semi-conservative", "biologie", "bio-replication"),
    ("observation astronomique infrarouge", "astronomie", "astro-infrared"),
    ("aquifères recharge", "sciences de la Terre", "earth-aquifer"),
    ("surapprentissage généralisation", "intelligence artificielle", "ai-overfitting"),
    ("abduction explication", "logique", "logic-abduction"),
])
def test_multidisciplinary_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    assert teach(corpus,query,domain)["references"][0]["id"]==expected


def test_map_pagination(corpus):
    from super_professeur.academy_knowledge import concept_map
    first=concept_map(corpus,limit=40)
    second=concept_map(corpus,offset=first["next_offset"],limit=40)
    third=concept_map(corpus,offset=second["next_offset"],limit=40)
    fourth=concept_map(corpus,offset=third["next_offset"],limit=40)
    fifth=concept_map(corpus,offset=fourth["next_offset"],limit=40)
    sixth=concept_map(corpus,offset=fifth["next_offset"],limit=40)
    assert [len(x["nodes"]) for x in (first,second,third,fourth,fifth,sixth)]==[40,40,40,40,40,6]
    assert sixth["next_offset"] is None
    assert len({n["id"] for page in (first,second,third,fourth,fifth,sixth) for n in page["nodes"]})==206


@pytest.mark.parametrize("query,domain,expected",[
    ("synapse chimique", "neurosciences", "neuro-synapse"),
    ("coût opportunité", "économie", "econ-opportunity"),
    ("module Young", "ingénierie", "eng-young"),
    ("recherche dichotomique", "algorithmique", "algo-binary-search"),
    ("dérivée directionnelle", "mathématiques", "math-directional"),
    ("cycle biogéochimique phosphore", "sciences environnementales", "env-phosphorus"),
])
def test_applied_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    result=teach(corpus,query,domain)
    assert result["references"][0]["id"]==expected
    assert result["mastery"]=="not_yet_verified"


@pytest.mark.parametrize("query,domain,expected",[
    ("incertitude Heisenberg", "physique quantique", "quant-uncertainty"),
    ("dilatation temps propre", "relativité", "rel-time"),
    ("lois Kirchhoff circuits", "électronique", "elec-kirchhoff"),
    ("cinématique inverse manipulateur", "robotique", "robot-inverse"),
    ("mémoire sémantique épisodique", "psychologie cognitive", "cog-semantic"),
    ("observations télescopiques Galilée", "histoire des sciences", "hist-galileo"),
])
def test_modern_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    result=teach(corpus,query,domain)
    assert result["references"][0]["id"]==expected
    assert result["mastery"]=="not_yet_verified"


@pytest.mark.parametrize("query,domain,expected",[
    ("fond diffus cosmologique", "cosmologie", "cosmo-cmb"),
    ("transformateur idéal", "génie électrique", "elecgen-transformer"),
    ("rétropropagation gradients", "intelligence artificielle", "ai-backpropagation"),
    ("échanges gazeux pulmonaires", "physiologie humaine", "health-gas-exchange"),
    ("phonème contraste phonologique", "linguistique", "ling-phoneme"),
    ("problème Gettier connaissance", "philosophie", "phil-gettier"),
])
def test_interdisciplinary_retrieval(corpus,query,domain,expected):
    assert corpus.search(query,domain)[0].id==expected
    result=teach(corpus,query,domain)
    assert result["references"][0]["id"]==expected
    assert result["mastery"]=="not_yet_verified"
