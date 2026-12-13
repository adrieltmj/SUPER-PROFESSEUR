"""ALEXANDRIA: local, bounded, versioned knowledge with source provenance."""
from dataclasses import asdict, dataclass
import hashlib
import json
import re
import unicodedata
from urllib.parse import urlsplit

MAX_DOCUMENTS = 1000
STOP = {"de","du","des","la","le","les","un","une","et","en","a","au","aux","pour","que","qui","est","dans","the","and","of","to","what","how","comment","quoi"}

def terms(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    return set(re.findall(r"[a-z0-9]+", folded)) - STOP

@dataclass(frozen=True)
class Document:
    id: str
    title: str
    domain: str
    body: str
    source: str
    status: str = "unreviewed"
    revision: int = 1
    reviewer: str = ""

    def __post_init__(self):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", self.id):
            raise ValueError("Invalid document ID")
        if not self.title.strip() or len(self.title)>200 or not self.domain.strip() or len(self.domain)>80:
            raise ValueError("Invalid title or domain")
        if not self.body.strip() or len(self.body)>12000 or len(self.source)>2000:
            raise ValueError("Invalid document body or source")
        url = urlsplit(self.source)
        if url.scheme!="https" or not url.hostname or url.username or url.password:
            raise ValueError("An HTTPS source is required")
        if self.status not in {"curated_reference","unreviewed","hypothesis","rejected"}:
            raise ValueError("Unknown evidence status")
        if type(self.revision) is not int or self.revision<1:
            raise ValueError("Invalid revision")
        if self.status=="curated_reference" and not self.reviewer.strip():
            raise ValueError("Curator required")

    @property
    def digest(self):
        return hashlib.sha256(json.dumps(asdict(self),ensure_ascii=False,sort_keys=True).encode()).hexdigest()

    def public(self):
        return {**asdict(self),"sha256":self.digest}

SEEDS = (
    Document("python-variables","Variables et affectation Python","informatique","Une affectation associe un nom à un objet. Dans x = 3, puis x = x + 2, la seconde affectation évalue d'abord le membre droit, puis associe x au résultat 5. Une variable ne désigne pas forcément un type fixe.","https://docs.python.org/3/tutorial/introduction.html","curated_reference",reviewer="foundation-editor"),
    Document("python-functions","Fonctions Python et paramètres","informatique","Une fonction est définie avec def. Les paramètres reçoivent les arguments lors de l'appel. return termine la fonction et fournit une valeur au programme appelant. Une fonction sans return explicite renvoie None.","https://docs.python.org/3/tutorial/controlflow.html#defining-functions","curated_reference",reviewer="foundation-editor"),
    Document("python-loops","Boucles et itération Python","informatique","Une boucle for parcourt les éléments d'un itérable. range(3) produit les entiers 0, 1 et 2. Une boucle while continue tant que sa condition est vraie ; il faut prévoir sa terminaison.","https://docs.python.org/3/tutorial/controlflow.html","curated_reference",reviewer="foundation-editor"),
    Document("math-equations","Équations linéaires et inconnues","mathématiques","Pour résoudre une équation, appliquer des opérations équivalentes aux deux membres. Si ax+b=c avec a non nul, x=(c-b)/a. Vérifier en remplaçant x dans l'équation initiale.","https://openstax.org/details/books/college-algebra-2e","curated_reference",reviewer="foundation-editor"),
    Document("math-proportions","Proportions et rapports","mathématiques","Deux grandeurs sont directement proportionnelles si leur rapport reste constant pour les valeurs non nulles. Une relation de la forme y=kx est représentée par une droite passant par l'origine.","https://openstax.org/details/books/college-algebra-2e","curated_reference",reviewer="foundation-editor"),
    Document("math-derivative","Dérivée et variation locale","mathématiques","La dérivée d'une fonction en un point, lorsqu'elle existe, est la limite du quotient des accroissements. Elle mesure le taux de variation local. Pour f(x)=x², la dérivée est 2x.","https://openstax.org/details/books/calculus-volume-1","curated_reference",reviewer="foundation-editor"),
    Document("physics-speed","Vitesse moyenne et unités","physique","La vitesse scalaire moyenne est la distance totale divisée par la durée totale. En unités SI, elle s'exprime en mètres par seconde. La vitesse vectorielle moyenne utilise le déplacement plutôt que la distance.","https://openstax.org/details/books/university-physics-volume-1","curated_reference",reviewer="foundation-editor"),
    Document("physics-force","Deuxième loi de Newton","physique","Dans un référentiel inertiel et pour une masse constante, la résultante des forces vaut la masse multipliée par l'accélération vectorielle. L'unité SI de force est le newton.","https://openstax.org/details/books/university-physics-volume-1","curated_reference",reviewer="foundation-editor"),
    Document("physics-energy","Énergie cinétique et travail","physique","Pour un objet de masse constante en mécanique classique, l'énergie cinétique vaut m v² / 2. Le travail total des forces égale la variation de l'énergie cinétique.","https://openstax.org/details/books/university-physics-volume-1","curated_reference",reviewer="foundation-editor"),
    Document("science-method","Hypothèse et preuve scientifique","recherche","Une hypothèse est une proposition à examiner. Une simulation peut tester les conséquences d'un modèle, mais elle ne constitue pas à elle seule une validation du monde physique. Consigner les conditions, les données et les incertitudes permet la reproduction.","https://www.nationalacademies.org/read/25303/chapter/1","curated_reference",reviewer="foundation-editor"),
)

from .knowledge_foundations import ROWS
from .knowledge_advanced import ROWS as ADVANCED_ROWS
from .knowledge_multidisciplinary import ROWS as MULTIDISCIPLINARY_ROWS
from .knowledge_applied import ROWS as APPLIED_ROWS
from .knowledge_modern import ROWS as MODERN_ROWS
from .knowledge_interdisciplinary import ROWS as INTERDISCIPLINARY_ROWS
from .knowledge_completion import ROWS as COMPLETION_ROWS

SEEDS = SEEDS + tuple(Document(*row, status="curated_reference", reviewer="ai-assisted-editorial-v1") for row in ROWS + ADVANCED_ROWS + MULTIDISCIPLINARY_ROWS + APPLIED_ROWS + MODERN_ROWS + INTERDISCIPLINARY_ROWS + COMPLETION_ROWS)

class Knowledge:
    def __init__(self, store):
        self.store = store

    def initialize(self):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS knowledge (id TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(id,revision))")
            existing = {row[0] for row in db.execute("SELECT DISTINCT id FROM knowledge")}
            count = db.execute("SELECT count(*) FROM knowledge").fetchone()[0]
            missing = [doc for doc in SEEDS if doc.id not in existing]
            if count + len(missing) > MAX_DOCUMENTS:
                raise ValueError("Corpus limit reached during seed migration")
            for doc in missing:
                db.execute("INSERT OR IGNORE INTO knowledge VALUES(?,?,?,?)",(doc.id,doc.revision,json.dumps(asdict(doc),ensure_ascii=False),doc.digest))

    def add(self, docs):
        """Operator-only import, atomic, append-only revisions."""
        if not 1 <= len(docs) <= MAX_DOCUMENTS:
            raise ValueError("Invalid batch size")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for doc in docs:
                existing = db.execute("SELECT revision,digest FROM knowledge WHERE id=? ORDER BY revision DESC LIMIT 1",(doc.id,)).fetchone()
                if existing and existing["revision"]==doc.revision and existing["digest"]==doc.digest:
                    continue
                if doc.revision != (existing["revision"]+1 if existing else 1):
                    raise ValueError("Revision must increment by one")
                if db.execute("SELECT count(*) FROM knowledge").fetchone()[0]>=MAX_DOCUMENTS:
                    raise ValueError("Corpus limit reached")
                db.execute("INSERT INTO knowledge VALUES(?,?,?,?)",(doc.id,doc.revision,json.dumps(asdict(doc),ensure_ascii=False),doc.digest))

    def latest(self):
        with self.store.connect() as db:
            rows=db.execute("SELECT payload,digest FROM knowledge k WHERE revision=(SELECT max(revision) FROM knowledge WHERE id=k.id) ORDER BY id").fetchall()
        docs=[]
        for row in rows:
            doc=Document(**json.loads(row["payload"]))
            if doc.digest!=row["digest"]:
                raise RuntimeError("Knowledge checksum mismatch")
            docs.append(doc)
        return docs

    def search(self, query, domain=None, limit=5, teaching=True):
        if not 1<=limit<=20 or not 1<=len(query)<=300:
            raise ValueError("Invalid search bounds")
        q=terms(query)
        scored=[]
        for doc in self.latest():
            if (domain and doc.domain!=domain) or doc.status=="rejected" or (teaching and doc.status!="curated_reference"):
                continue
            score=3*len(q & terms(doc.title))+len(q & terms(doc.body))+len(q & terms(doc.domain))
            if score:
                scored.append((score,doc))
        scored.sort(key=lambda item:(-item[0],item[1].id))
        return [doc for _,doc in scored[:limit]]
