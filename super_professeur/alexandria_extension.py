"""Original reference candidates and quarantined operator imports."""
from collections import Counter
from .knowledge import Document,terms
from .science import digest
from .sapiens_unified import normalized
from .alexandria_foundations import notes as foundations

PHYS="https://openstax.org/details/books/university-physics-volume-1"
ECON="https://openstax.org/details/books/principles-economics-3e"
SOC="https://openstax.org/details/books/introduction-sociology-3e"
PSY="https://openstax.org/details/books/psychology-2e"
MET="https://www.bipm.org/en/publications/si-brochure"
TEST="https://docs.python.org/3/library/unittest.html"
SPECS=(
("stress","Contrainte mécanique moyenne","industrie","Sous une force axiale normale F uniformément répartie sur une section A, la contrainte moyenne vaut F/A. Ce calcul ne représente ni les concentrations locales de contrainte ni la résistance réelle de la pièce.",PHYS),
("strain","Déformation relative","industrie","La déformation longitudinale moyenne est la variation de longueur divisée par la longueur initiale. Elle est sans dimension. Le modèle linéaire élastique est limité à son domaine de validité.",PHYS),
("torque","Moment d'une force","industrie","Le moment d'une force par rapport à un point est le produit vectoriel du vecteur position par la force. Sa norme dépend du bras de levier perpendiculaire. Son unité SI est le newton-mètre.",PHYS),
("efficiency","Rendement énergétique","industrie","Le rendement d'un dispositif, dans un bilan énergétique défini, rapporte l'énergie utile à l'énergie fournie. Identifier les frontières du système, la durée et les pertes avant de comparer des rendements.",PHYS),
("dimensions","Unités et cohérence dimensionnelle","industrie","Convertir toutes les dimensions dans des unités cohérentes avant les calculs. Une longueur multipliée par une longueur donne une aire ; trois longueurs donnent un volume. Les unités ne garantissent pas la justesse du modèle.",MET),
("measurement","Mesures et répétabilité","industrie","Répéter une mesure dans des conditions définies aide à examiner sa dispersion. La répétabilité n'établit pas à elle seule l'exactitude : les biais et les conditions d'étalonnage doivent aussi être examinés.",MET),
("opportunity","Coût d'opportunité","sciences humaines et économie","Le coût d'opportunité d'un choix correspond à la valeur de la meilleure option abandonnée. Le coût monétaire ne représente donc pas toujours l'ensemble des renoncements associés à une décision.",ECON),
("supply-demand","Offre et demande","sciences humaines et économie","Dans un modèle concurrentiel simple, le prix et la quantité d'équilibre sont associés à l'égalité de la quantité offerte et demandée. Les hypothèses de marché et les autres facteurs doivent être explicités.",ECON),
("real-nominal","Valeurs nominales et réelles","sciences humaines et économie","Une valeur nominale est exprimée dans les prix de la période observée. Une comparaison réelle entre périodes utilise un ajustement des prix. Le résultat dépend de l'indice et de la période de référence.",ECON),
("social","Normes et institutions","sciences humaines et économie","Les normes sociales sont des attentes partagées qui orientent les comportements. Les institutions structurent durablement certaines interactions. Leur fonctionnement dépend du contexte historique et social.",SOC),
("correlation","Corrélation et causalité","sciences humaines et économie","Une association statistique entre deux variables ne prouve pas que l'une cause l'autre. Une cause commune, une sélection des observations ou un hasard peuvent aussi expliquer cette association.",PSY),
("bias","Biais de sélection","sciences humaines et économie","Un échantillon peut donner une représentation déformée de sa population lorsque les mécanismes de sélection sont liés aux caractéristiques étudiées. Augmenter l'effectif ne supprime pas nécessairement ce biais.",PSY),
("requirements","Définir un besoin technique","savoir-faire","Avant de concevoir une solution, distinguer objectif, contraintes, ressources et critères d'acceptation. Décrire les exigences par des grandeurs ou des observations vérifiables, sans présumer la solution.",None),
("unit-check","Contrôler un calcul professionnel","savoir-faire","Écrire les hypothèses et les unités, effectuer le calcul, puis vérifier les dimensions et l'ordre de grandeur. Comparer si possible à un second calcul indépendant et documenter les écarts.",None),
("test-cases","Préparer un plan de tests","savoir-faire","Définir l'entrée, le comportement attendu et le critère de réussite de chaque test. Couvrir les cas usuels, les limites et les entrées invalides. Conserver la version testée et les résultats.",TEST),
("traceability","Traçabilité d'une réalisation","savoir-faire","Conserver la version des données, des outils et des paramètres de calcul, ainsi que les hypothèses et les résultats. Une empreinte numérique contrôle l'intégrité d'un fichier, non la validité de son contenu.",None),
("review","Relecture professionnelle","savoir-faire","Examiner séparément les exigences, les hypothèses, les résultats et les risques. Documenter chaque défaut et sa correction ; distinguer la vérification de conformité et la validation de l'usage réel.",None),
("handover","Transmission d'une méthode","savoir-faire","Présenter le but d'une méthode, ses prérequis, ses étapes et ses limites. Faire reproduire la démarche sur un autre cas et demander à l'apprenant d'expliquer les choix effectués.",None),
)
# A self-authored method note with no external reference is not represented as an externally cited fact.
INTERNAL="https://github.com/adrieltmj/SUPER-PROFESSEUR"
def notes():
    return [Document("alex-pro-"+i,t,d,b,u or INTERNAL,status="unreviewed") for i,t,d,b,u in SPECS]

def audit(documents):
    if not isinstance(documents,list) or not 1<=len(documents)<=1000 or any(not isinstance(d,Document) for d in documents):
        raise ValueError("Expected 1–1000 documents")
    ids=set();bodies={};duplicates=[]
    for d in sorted(documents,key=lambda v:(v.id,v.revision)):
        if d.id in ids:raise ValueError("Use one current revision per ID")
        ids.add(d.id);key=normalized(d.body)
        if key in bodies:duplicates.append([bodies[key],d.id])
        else:bodies[key]=d.id
    data={"documents":len(documents),"domains":dict(sorted(Counter(d.domain for d in documents).items())),
          "duplicate_normalized_bodies":duplicates,"corpus_sha256":digest([d.public() for d in sorted(documents,key=lambda v:v.id)]),
          "semantic_duplicates_excluded":False,"source_licenses_verified":False,"scientific_validation":False}
    return data|{"report_sha256":digest(data)}

def catalog():
    docs=foundations()+notes()
    return audit(docs)|{"original_notes":len(docs),"new_notes":len(notes()),"all_unreviewed":True,
                         "external_reference_pointers_verified":False,"training_performed":False}

def search(query,domain=None,limit=10):
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid search")
    q=terms(query);rank=[]
    for d in foundations()+notes():
        if domain is not None and d.domain!=domain:continue
        score=3*len(q&terms(d.title))+len(q&terms(d.body))
        if score:rank.append((score,d))
    return {"results":[d.public()|{"score":s,"eligible_as_verified_teaching":False} for s,d in sorted(rank,key=lambda r:(-r[0],r[1].id))[:limit]],
            "scientific_claim_verified":False,"scope":"unreviewed_original_notes"}

def admission(entries,existing,*,allow_import=False):
    """External documents: declared rights, exact duplicates rejected, no teaching promotion."""
    if allow_import is not True:raise ValueError("Explicit import authorization required")
    if not isinstance(entries,list) or not 1<=len(entries)<=50:raise ValueError("Expected 1–50 entries")
    known_ids={d.id for d in existing};seen={normalized(d.body) for d in existing}
    candidates=[];rights=[]
    for r in entries:
        if not isinstance(r,dict) or set(r)!={"id","title","domain","body","source","license","attribution","rights_confirmed"}:
            raise ValueError("Invalid import record")
        if any(not isinstance(r[k],str) for k in ("id","title","domain","body","source","license","attribution")) or r["license"] not in ("CC0-1.0","CC-BY-4.0","operator-owned") or r["rights_confirmed"] is not True or not 1<=len(r["attribution"].strip())<=500:
            raise ValueError("Rights declaration and attribution required")
        d=Document(r["id"],r["title"],r["domain"],r["body"],r["source"],status="unreviewed")
        body=normalized(d.body)
        if d.id in known_ids or body in seen:raise ValueError("Duplicate ID or normalized body")
        known_ids.add(d.id);seen.add(body);candidates.append(d)
        rights.append({"id":d.id,"document_sha256":d.digest,"license_declared":r["license"],"attribution":r["attribution"]})
    # Return an admission candidate package; don't discard rights metadata by importing into old Knowledge schema.
    data={"documents":[d.public() for d in candidates],"rights":rights,"status":"quarantined_candidate_package",
          "rights_independently_verified":False,"persisted_to_teaching_library":False,"training_allowed":False}
    return data|{"report_sha256":digest(data)}

def install(knowledge,*,allow_import=False):
    if allow_import is not True:raise ValueError("Explicit local import required")
    knowledge.add(foundations()+notes())
    return catalog()|{"imported_as":"unreviewed","automatic_promotion":False}
