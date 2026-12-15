"""Original bounded teaching notes; source pointers are not source verification."""
from collections import Counter
from .knowledge import Document,terms
from .science import digest

MATH="https://openstax.org/details/books/calculus-volume-1"
ALGEBRA="https://openstax.org/details/books/college-algebra-2e"
PHYSICS="https://openstax.org/details/books/university-physics-volume-1"
THERMAL="https://openstax.org/details/books/university-physics-volume-2"
CHEM="https://openstax.org/details/books/chemistry-2e"
BIO="https://openstax.org/details/books/biology-2e"
PY="https://docs.python.org/3/tutorial/"
# id, title, domain, original explanatory note, recommended source for review
SPECS=(
("rational","Fractions et opérations","mathématiques","Pour additionner deux fractions, choisir un dénominateur commun puis additionner les numérateurs. Un dénominateur ne peut pas être nul. Simplifier en divisant numérateur et dénominateur par un même facteur non nul.",ALGEBRA),
("quadratic","Équation du second degré","mathématiques","Pour ax²+bx+c=0 avec a non nul et coefficients réels, le discriminant b²−4ac indique le nombre de racines réelles distinctes : deux s'il est positif, une s'il est nul, aucune s'il est négatif.",ALGEBRA),
("polynomial","Polynômes et coefficients","mathématiques","Deux polynômes à coefficients réels représentent la même fonction sur les réels si et seulement si leurs coefficients correspondants sont égaux après regroupement des termes.",ALGEBRA),
("integral","Intégrale définie","mathématiques","Si f est continue sur [a,b] et F une primitive de f, l'intégrale de a à b vaut F(b)−F(a). Une intégrale signée ne représente pas toujours une aire géométrique positive.",MATH),
("chain","Dérivation composée","mathématiques","Si g est dérivable en x et f dérivable en g(x), la dérivée de f(g(x)) est f'(g(x)) multipliée par g'(x).",MATH),
("sequence","Suite arithmétique","mathématiques","Une suite arithmétique ajoute une constante r à chaque terme. Si le premier terme est u0, alors un=u0+nr. Une suite finie de mesures ne suffit pas à démontrer que ce modèle reste vrai indéfiniment.",ALGEBRA),
("momentum","Quantité de mouvement","physique","En mécanique classique, la quantité de mouvement d'un point matériel est le produit de sa masse et de sa vitesse vectorielle. La quantité de mouvement totale se conserve si la résultante des forces extérieures est nulle.",PHYSICS),
("acceleration","Accélération constante","physique","Sur un axe, si l'accélération a est constante, la vitesse vaut v0+at et la position x0+v0t+at²/2. Les signes dépendent de l'orientation de l'axe.",PHYSICS),
("power","Travail et puissance","physique","La puissance moyenne est le travail divisé par la durée correspondante. Une puissance instantanée mécanique peut être calculée par le produit scalaire force-vitesse.",PHYSICS),
("spring","Oscillateur idéal","physique","Pour une masse m positive attachée à un ressort linéaire de raideur k positive, sans frottement, la pulsation propre vaut la racine carrée de k/m. Ce modèle ne décrit pas tous les ressorts réels.",PHYSICS),
("heat","Capacité thermique","physique","Sans changement de phase et avec capacité thermique C constante, l'énergie thermique reçue par un système fermé sans autre transfert énergétique vaut C fois sa variation de température.",THERMAL),
("ohm","Résistance idéale","physique","Pour un conducteur ohmique à résistance constante, U=RI. La puissance dissipée vaut RI². Le modèle ne s'applique pas sans précaution aux composants non linéaires.",THERMAL),
("amount","Quantité de matière","chimie","La quantité de matière n est le rapport de la masse m à la masse molaire M, avec unités cohérentes. Par exemple g divisés par g/mol donnent mol. La masse molaire doit correspondre à l'espèce étudiée.",CHEM),
("concentration","Concentration molaire","chimie","La concentration molaire est la quantité de soluté divisée par le volume total de solution. À quantité de soluté constante, augmenter le volume diminue cette concentration.",CHEM),
("mass-fraction","Fraction massique","chimie","La fraction massique d'un constituant est sa masse divisée par la masse totale du mélange. Les fractions de tous les constituants totalisent un, pour une description complète du mélange.",CHEM),
("stoichiometry","Conservation des atomes","chimie","Une équation chimique équilibrée conserve le nombre d'atomes de chaque élément. Les coefficients stœchiométriques expriment des proportions molaires ; ils ne garantissent pas à eux seuls qu'une réaction se produise.",CHEM),
("ideal-gas","Gaz parfait","chimie","Dans le modèle du gaz parfait, pV=nRT. Employer une température absolue en kelvins et des unités cohérentes. Des écarts peuvent apparaître lorsque les interactions et volumes moléculaires deviennent importants.",CHEM),
("equilibrium","Équilibre chimique dynamique","chimie","À l'équilibre dynamique d'une réaction réversible, les vitesses directe et inverse sont égales. Les concentrations ne sont pas nécessairement égales entre espèces.",CHEM),
("cell","Cellules et membranes","biologie","La membrane plasmique sépare le milieu intérieur de la cellule de son environnement et contrôle de nombreux échanges. Toutes les cellules ne possèdent pas un noyau entouré d'une membrane.",BIO),
("dna","ADN et information génétique","biologie","L'ADN contient une information portée par la séquence de ses nucléotides. L'expression des gènes dépend de mécanismes de régulation ; une séquence ne détermine pas seule tous les caractères observés.",BIO),
("mitosis","Mitose et chromosomes","biologie","La mitose sépare les chromosomes dupliqués en deux ensembles. Elle intervient dans le cycle cellulaire eucaryote ; la division du cytoplasme est un processus distinct.",BIO),
("photosynthesis","Photosynthèse","biologie","Les organismes photosynthétiques convertissent l'énergie lumineuse en énergie chimique. Chez les plantes, la fixation du carbone utilise notamment des produits des réactions dépendantes de la lumière.",BIO),
("population","Croissance de population","biologie","Une population qui double à intervalles constants suit un modèle exponentiel idéal. Les ressources limitées, la mortalité et les interactions écologiques peuvent modifier cette dynamique.",BIO),
("sampling","Échantillonnage biologique","biologie","La fréquence observée d'un caractère est le nombre d'individus observés portant ce caractère divisé par l'effectif observé. Sa généralisation à une population dépend notamment du plan d'échantillonnage.",BIO),
("lists","Listes et indices Python","informatique","Une liste Python est une séquence mutable. Les indices non négatifs commencent à zéro ; accéder à un indice situé hors de la liste déclenche IndexError.",PY),
("dict","Dictionnaires Python","informatique","Un dictionnaire associe des clés hachables à des valeurs. L'affectation à une clé déjà présente remplace sa valeur ; elle ne crée pas une seconde entrée pour cette clé.",PY),
("functions","Arguments et valeurs de retour","informatique","Un appel de fonction associe ses arguments aux paramètres selon la signature. Une instruction return renvoie une valeur et termine l'exécution de cet appel.",PY),
("exceptions","Gestion des exceptions","informatique","Un bloc try permet de gérer des exceptions dans des clauses except. Il faut traiter les erreurs attendues sans masquer systématiquement les défauts inattendus.",PY),
("loops","Boucles imbriquées","informatique","Deux boucles indépendantes de n et m itérations exécutent n fois m fois leur corps interne, si aucune interruption ne survient. Le coût du corps interne reste à prendre en compte.",PY),
("test","Tests et cas limites","informatique","Un test d'une fonction compare son résultat à une attente explicite pour une entrée donnée. Un test réussi ne démontre pas la correction pour toutes les entrées possibles ; ajouter des cas limites et des entrées invalides.",PY),
)

def notes():
    result=[Document("alex-"+ident,title,domain,body,url,status="unreviewed") for ident,title,domain,body,url in SPECS]
    if len({d.id for d in result})!=len(result) or len({d.body for d in result})!=len(result):raise RuntimeError("Duplicate knowledge note")
    return result

def manifest():
    docs=notes()
    data={"notes":len(docs),"domains":dict(sorted(Counter(d.domain for d in docs).items())),
          "documents_sha256":digest([d.public() for d in docs]),
          "origin":"original_educational_summaries","source_pointers_verified_live":False,
          "independent_review_completed":False,"eligible_as_verified_teaching":False,
          "training_performed":False}
    return data|{"report_sha256":digest(data)}

def install(knowledge,*,allow_import=False):
    if allow_import is not True:raise ValueError("Explicit local import required")
    knowledge.add(notes())
    return manifest()|{"imported_as":"unreviewed","automatic_promotion":False}

def search(query,domain=None,limit=10):
    if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid knowledge query")
    q=terms(query);items=[]
    for d in notes():
        if domain and d.domain!=domain:continue
        score=3*len(q&terms(d.title))+len(q&terms(d.body))
        if score:items.append((score,d))
    return {"results":[d.public()|{"score":score,"eligible_as_verified_teaching":False} for score,d in sorted(items,key=lambda r:(-r[0],r[1].id))[:limit]],
            "scope":"unreviewed_original_reference_notes","scientific_claim_verified":False}
