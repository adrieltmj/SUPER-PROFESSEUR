"""Original review candidates, prerequisite navigation and provenance-aware catalogue."""
from collections import Counter
from .knowledge import Document,terms
from .alexandria_foundations import notes as foundations
from .alexandria_extension import notes as extension,audit
from .science import digest
from fractions import Fraction as F

MATH="https://openstax.org/details/books/calculus-volume-1"
ALG="https://openstax.org/details/books/college-algebra-2e"
PHYS="https://openstax.org/details/books/university-physics-volume-1"
THERM="https://openstax.org/details/books/university-physics-volume-2"
CHEM="https://openstax.org/details/books/chemistry-2e"
BIO="https://openstax.org/details/books/biology-2e"
ECON="https://openstax.org/details/books/principles-economics-3e"
SOC="https://openstax.org/details/books/introduction-sociology-3e"
LOCAL="https://github.com/adrieltmj/SUPER-PROFESSEUR"
# Original French instructional summaries, not excerpts or verified citations.
# Each includes an explicit application method and limitation.
SPECS=(
("matrix","Systèmes linéaires","mathématiques","Une matrice augmentée regroupe les coefficients et les seconds membres d'un système. Les opérations élémentaires sur les lignes préservent son ensemble de solutions.","Réduire la matrice puis substituer la solution dans chaque équation.","Une solution unique exige un rang suffisant; les systèmes non linéaires nécessitent d'autres méthodes.",ALG,("alex-rational",)),
("determinant","Déterminant et inversibilité","mathématiques","Une matrice carrée est inversible si et seulement si son déterminant est non nul. Pour une matrice 2×2 de lignes (a,b) et (c,d), il vaut ad−bc.","Calculer le déterminant puis vérifier l'inverse par multiplication.","Ce critère exact ne mesure pas le conditionnement numérique.",ALG,("grand-matrix",)),
("taylor","Approximation de Taylor","mathématiques","Le polynôme de Taylor d'ordre n construit autour d'un point utilise les dérivées jusqu'à l'ordre n, pondérées par les factorielles.","Comparer l'approximation à une valeur connue et examiner un reste justifié.","La convergence d'une série infinie ne découle pas de la seule existence de dérivées.",MATH,("alex-chain",)),
("variance","Variance et dispersion","mathématiques","La variance d'une population finie est la moyenne des carrés des écarts à sa moyenne. Sa racine carrée a la même unité que les observations.","Calculer la moyenne, les écarts, puis la moyenne des carrés.","Pour estimer une variance de population par échantillon, la convention du dénominateur dépend de l'estimateur.",LOCAL,("alex-sampling",)),
("conditional","Probabilité conditionnelle","mathématiques","Lorsque P(B)>0, P(A|B)=P(A∩B)/P(B). L'indépendance signifie que connaître B ne change pas P(A).","Utiliser un tableau d'effectifs ou une distribution conjointe explicite.","Une probabilité conditionnelle n'établit pas une relation causale.",LOCAL,("grand-variance",)),
("gradient","Gradient et optimum","mathématiques","Le gradient rassemble les dérivées partielles d'une fonction différentiable. À un minimum local intérieur, il doit être nul.","Calculer les dérivées et examiner la courbure ou comparer les valeurs admissibles.","Un gradient nul peut aussi correspondre à un maximum ou à un point selle.",MATH,("alex-chain",)),
("fluid","Pression hydrostatique","physique","Dans un liquide immobile de masse volumique constante soumis à une gravité uniforme, la pression augmente avec la profondeur selon Δp=ρgΔh.","Fixer une pression de référence, une profondeur et des unités cohérentes.","Le modèle ne couvre pas les écoulements ni les variations importantes de densité.",PHYS,("alex-pro-dimensions",)),
("buoyancy","Poussée d'Archimède","physique","Dans un fluide au repos soumis à la gravité, la poussée est dirigée vers le haut et égale au poids du fluide déplacé, dans les conditions usuelles du modèle hydrostatique.","Déterminer le volume immergé et calculer ρgV.","Les effets de surface et les accélérations du fluide demandent un modèle complémentaire.",PHYS,("grand-fluid",)),
("conduction","Conduction thermique stationnaire","physique","Pour une plaque homogène plane de conductivité k constante, la puissance thermique conduite en régime stationnaire vaut kAΔT/L en valeur absolue.","Exprimer la surface et l'épaisseur en unités SI et comparer les résistances thermiques.","Néglige notamment les ponts thermiques et les effets transitoires.",THERM,("alex-heat",)),
("capacitor","Condensateur idéal","physique","Un condensateur linéaire de capacité C porte une charge Q=CU. Son énergie stockée est CU²/2.","Calculer la charge et l'énergie à une tension donnée.","Les pertes, tensions de claquage et capacités non linéaires ne sont pas représentées.",THERM,("alex-ohm",)),
("waves","Période et longueur d'onde","physique","Pour une onde périodique progressive, la fréquence vaut l'inverse de la période et la longueur d'onde vaut la vitesse de phase divisée par la fréquence.","Mesurer une période et préciser la vitesse de phase du milieu.","La vitesse de groupe peut différer de la vitesse de phase.",PHYS,("alex-acceleration",)),
("limiting","Réactif limitant","chimie","Pour une réaction équilibrée et un modèle de conversion complète, le plus petit rapport quantité initiale/coefficient stœchiométrique parmi les réactifs fixe l'avancement maximal.","Calculer les rapports molaires et vérifier les quantités restantes.","Ne prédit pas la cinétique, l'équilibre réel ni les réactions secondaires.",CHEM,("alex-stoichiometry",)),
("dilution","Dilution d'une solution","chimie","Si la quantité de soluté est conservée lors d'une dilution, les produits concentration molaire × volume de solution sont égaux avant et après.","Exprimer les deux volumes dans la même unité.","Une réaction, une perte de soluté ou une précipitation invalide cette conservation simple.",CHEM,("alex-concentration",)),
("ph","Activité et pH","chimie","Le pH est défini par le logarithme décimal négatif de l'activité des ions hydrogène selon la convention chimique usuelle.","Pour une approximation diluée, préciser les hypothèses reliant activité et concentration.","La concentration seule n'est pas une mesure exacte de l'activité dans toutes les solutions.",CHEM,("alex-concentration",)),
("enzymes","Enzymes et catalyse","biologie","Une enzyme accélère une réaction en modifiant son chemin cinétique. Un catalyseur ne déplace pas à lui seul l'équilibre thermodynamique.","Comparer des vitesses dans des conditions définies de température et de substrat.","Les enzymes peuvent être inhibées ou dénaturées.",BIO,("alex-equilibrium",)),
("ecosystem","Flux dans les écosystèmes","biologie","La matière circule entre organismes et environnement, tandis que l'énergie traverse les réseaux trophiques et se dissipe notamment sous forme de chaleur.","Définir les frontières de l'écosystème et distinguer stocks et flux.","Un bilan simple ne représente pas toutes les interactions écologiques.",BIO,("alex-photosynthesis",)),
("beam","Flexion élastique des poutres","industrie","Dans le modèle d'une poutre linéaire élastique élancée, la courbure dépend du moment fléchissant et de la rigidité de flexion EI.","Définir les appuis, les charges et la section avant tout calcul.","Ne certifie pas la tenue d'une structure réelle, le flambement ou la fatigue.",PHYS,("alex-pro-stress","alex-pro-strain")),
("tolerance","Tolérance dimensionnelle","industrie","Une tolérance précise l'intervalle admissible d'une dimension selon une spécification. Elle se distingue de l'incertitude du moyen de mesure.","Comparer la spécification, la mesure et sa règle de décision.","Une mesure au voisinage d'une limite nécessite de considérer son incertitude.",LOCAL,("alex-pro-measurement",)),
("balance","Bilan de matière","industrie","La variation du stock de matière dans un volume de contrôle égale le flux net entrant, en tenant compte des sources et puits pour l'espèce étudiée.","Lister entrées, sorties, accumulation et éventuelles transformations.","Le bilan total de masse ne doit pas confondre réactions chimiques et création de masse.",CHEM,("alex-stoichiometry",)),
("maintenance","Maintenance préventive","savoir-faire","La maintenance préventive organise des interventions avant certaines défaillances attendues, en fonction des usages et des risques.","Identifier les modes de défaillance, les critères de surveillance et les interventions autorisées.","Un calendrier générique ne remplace pas les consignes du fabricant ni les règles de sécurité.",LOCAL,("alex-pro-requirements",)),
("cad","Conception paramétrique","industrie","Un modèle paramétrique relie une géométrie à des paramètres et contraintes. Une modification peut se propager aux éléments dépendants.","Identifier les dimensions pilotantes et contrôler les contraintes après modification.","Une géométrie valide ne garantit pas sa fabricabilité ou sa résistance.",LOCAL,("alex-pro-dimensions",)),
("feedback","Commande en boucle fermée","industrie","Une commande en boucle fermée utilise une mesure de la sortie pour ajuster l'action en fonction d'un objectif.","Définir consigne, mesure, erreur et réponse du procédé.","Un retour mal réglé peut entraîner oscillations ou instabilité.",LOCAL,("alex-pro-requirements",)),
("complexity","Complexité algorithmique","informatique","Une borne asymptotique décrit la croissance du coût selon la taille des entrées, sous un modèle de calcul spécifié.","Identifier l'opération dominante et distinguer cas moyen et pire cas.","Une notation asymptotique ne mesure pas directement le temps réel sur un appareil.",LOCAL,("alex-loops",)),
("transactions","Transactions et cohérence","informatique","Une transaction regroupe des opérations selon les garanties du système de stockage. L'atomicité empêche une validation partielle du groupe.","Définir une opération indivisible et tester la restauration après erreur.","Les garanties d'isolation et de durabilité dépendent du moteur et de sa configuration.",LOCAL,("alex-dict",)),
("elasticity","Élasticité de la demande","économie","L'élasticité-prix locale de la demande rapporte la variation relative infinitésimale de la quantité demandée à celle du prix.","Préciser la convention de signe et comparer des variations cohérentes.","Elle dépend du marché, de la période et des facteurs maintenus constants.",ECON,("alex-pro-supply-demand",)),
("productivity","Productivité et ressources","économie","Une mesure de productivité rapporte une production à une quantité de ressources utilisée pendant une période définie.","Préciser le produit, le volume de ressources et la période.","Un ratio isolé ne mesure pas nécessairement la qualité ou le bien-être.",ECON,("alex-pro-opportunity",)),
("institutions","Analyse des institutions","sciences humaines","Une analyse institutionnelle examine les règles formelles et informelles qui structurent les interactions collectives.","Comparer des cas en précisant leur contexte historique et les sources.","Une comparaison descriptive ne démontre pas un mécanisme causal universel.",SOC,("alex-pro-social",)),
("argument","Prémisses et conclusion","philosophie","Un argument déductif est valide si aucune situation compatible avec toutes ses prémisses ne rend sa conclusion fausse.","Identifier les prémisses, chercher un contre-exemple et examiner séparément leur vérité.","La validité logique ne garantit pas la vérité des prémisses.",LOCAL,()),
("knowledge","Justification et révision","philosophie","Une affirmation doit être distinguée des raisons invoquées pour la soutenir. Une nouvelle preuve pertinente peut justifier la révision d'une croyance.","Expliciter ce qui compterait comme preuve contraire.","Il existe plusieurs théories philosophiques de la connaissance.",LOCAL,("grand-argument",)),
("syntax","Syntaxe et sens","langues","La syntaxe décrit notamment les relations entre constituants d'un énoncé. L'interprétation dépend aussi du lexique et du contexte.","Comparer plusieurs phrases en modifiant un seul constituant à la fois.","Les règles et catégories ne se transposent pas mécaniquement entre langues.",LOCAL,()),
("translation","Traduction et ambiguïté","langues","Une traduction cherche à préserver le sens pertinent et les fonctions de l'énoncé, plutôt que chaque mot isolément.","Repérer les ambiguïtés, le registre et le contexte avant de choisir une formulation.","Une traduction peut perdre certaines nuances culturelles ou stylistiques.",LOCAL,("grand-syntax",)),
("experiment","Protocole expérimental","savoir-faire","Un protocole indique les hypothèses, conditions, mesures et critères de comparaison avant l'expérience.","Définir une variable, une référence, des répétitions et les écarts acceptables.","Un protocole reproductible peut néanmoins contenir un biais systématique.",LOCAL,("alex-pro-measurement","grand-conditional")),
)

def new_notes():
    return [Document("grand-"+i,t,d,b+"\nMéthode : "+m+"\nLimites : "+l,u,status="unreviewed")
            for i,t,d,b,m,l,u,p in SPECS]

def library():
    docs=foundations()+extension()+new_notes()
    by_id={d.id:d for d in docs}
    if len(by_id)!=len(docs):raise RuntimeError("Duplicate catalogue ID")
    graph={d.id:[] for d in docs}
    for i,t,d,b,m,l,u,p in SPECS:graph["grand-"+i]=list(p)
    # Every declared prerequisite must exist and the graph must be acyclic.
    def visit(k,active,done):
        if k in active or k not in by_id:raise RuntimeError("Invalid prerequisite graph")
        if k in done:return
        active.add(k)
        for parent in graph[k]:visit(parent,active,done)
        active.remove(k);done.add(k)
    done=set()
    for k in graph:visit(k,set(),done)
    return docs,graph

def manifest():
    docs,graph=library();r=audit(docs)
    if r["duplicate_normalized_bodies"]:raise RuntimeError("Duplicate teaching body")
    data={"notes":len(docs),"added_notes":len(new_notes()),"domains":r["domains"],"corpus_sha256":r["corpus_sha256"],
          "prerequisites_sha256":digest(graph),"prerequisite_edges":sum(map(len,graph.values())),
          "all_unreviewed":True,"source_pointers_verified_live":False,"independent_review_completed":False,
          "training_performed":False,"bulk_external_ingestion_performed":False}
    return data|{"report_sha256":digest(data)}

def search(query,domain=None,limit=10):
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(limit) is not int or not 1<=limit<=20:raise ValueError("Invalid catalogue query")
    docs,graph=library()
    if domain is not None and domain not in {d.domain for d in docs}:raise ValueError("Unknown domain")
    q=terms(query);df=Counter(t for d in docs for t in terms(d.title+" "+d.body))
    # Exact inverse-frequency weighting, title matches emphasized. No semantic encoder.
    rank=[]
    for d in docs:
        if domain is not None and d.domain!=domain:continue
        title,body=terms(d.title),terms(d.body)
        matches=q&(title|body)
        score=sum((F(3*int(t in title)+int(t in body),df[t]) for t in matches),F(0))
        if score:rank.append((score,d,sorted(matches)))
    return {"results":[d.public()|{"score":str(s),"matched_terms":m,"prerequisites":graph[d.id],"eligible_as_verified_teaching":False} for s,d,m in sorted(rank,key=lambda r:(-r[0],r[1].id))[:limit]],
            "scope":"original_unreviewed_lexical_catalogue","semantic_search_qualified":False,"scientific_claim_verified":False}

def reading_path(ident):
    docs,graph=library();by_id={d.id:d for d in docs}
    if ident not in by_id:raise LookupError("Note unavailable")
    ordered=[];seen=set()
    def visit(k):
        if k in seen:return
        for p in graph[k]:visit(p)
        seen.add(k);ordered.append(by_id[k].public()|{"prerequisites":graph[k],"eligible_as_verified_teaching":False})
    visit(ident)
    data={"target":ident,"notes":ordered,"ordering":"declared_prerequisites_before_target",
          "prerequisite_completeness_verified":False,"scientific_claim_verified":False,"training_allowed":False}
    return data|{"report_sha256":digest(data)}

def install(knowledge,*,allow_import=False):
    if allow_import is not True:raise ValueError("Explicit local import required")
    docs,_=library();knowledge.add(docs)
    return manifest()|{"imported_as":"unreviewed","automatic_promotion":False}
