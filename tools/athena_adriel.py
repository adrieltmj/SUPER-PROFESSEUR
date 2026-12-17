"""ADRIEL. python tools/athena_adriel.py [--experiment | --test | --quiz civil:1 | --questions | --score replies.json | --review sources.json]
--discover history:4 queries two bibliographic indexes on demand. Save JSON with > candidates.json.
--plan replies.json suggests exercises from practice responses.
--holdout exports reserved science prompts. --evaluate predictions.json scores their responses.
Replies are a JSON object mapping question IDs to exact strings, units separate
in prompts. Review input is a list of {target, source, text} records.
"""
import argparse
import json
import random
from pathlib import Path
from fractions import Fraction
if __package__:
    from . import athena_advanced_technologies as tech
    from .athena_science_corpus import generate
    from .athena_universal_mastery import curriculum
    from .logos_code_execution_policy import sha
else:
    import athena_advanced_technologies as tech
    from athena_science_corpus import generate
    from athena_universal_mastery import curriculum
    from logos_code_execution_policy import sha




# Each pair contrasts two concepts through concrete cases.
DATA = """civil:1|Une structure transmet les charges aux appuis.|Élément vertical soutenant une poutre|poteau|Élément horizontal franchissant une ouverture|linteau
mechanical:1|Une machine simple peut modifier la direction ou l’intensité d’une force.|Barre pivotant sur un appui|levier|Roue à gorge guidant une corde|poulie
electrical:1|On distingue les matériaux selon la facilité de déplacement des charges dans les conditions usuelles.|Cuivre|conducteur|Verre sec|isolant
industrial:1|Un processus transforme des entrées en sorties. On fixe d’abord les limites de l’atelier.|Papier reçu par une imprimerie|entrée|Livre livré par cette imprimerie|sortie
architecture:1|Un plan représente une coupe horizontale. Une façade montre une face extérieure.|Répartition des pièces vue de dessus|plan|Aspect extérieur de face|façade
energy:1|On nomme une source selon le phénomène naturel exploité.|Rayonnement du Soleil|solaire|Mouvement du vent|éolien
medicine:1|Un symptôme est ressenti. Une mesure instrumentale donne une observation chiffrée.|Sensation de fatigue rapportée|symptôme|Température lue au thermomètre|mesure
pharmacy:2|Dans une formulation, les composants ont des fonctions différentes.|Composant responsable de l’effet thérapeutique recherché|principe actif|Composant servant uniquement à donner une couleur|excipient
agronomy:1|Les racines absorbent de l’eau et les feuilles vertes captent la lumière.|Organe souterrain d’absorption du blé|racine|Organe plat et vert du blé captant la lumière|feuille
geology:1|Une roche peut réunir plusieurs minéraux. Un minéral a une structure et une composition caractéristiques.|Granite composé de quartz et de feldspaths|roche|Cristal de quartz|minéral
ecology:1|Un habitat fournit les conditions de vie d’une espèce. On le décrit à son échelle.|Milieu d’un poisson de lac|aquatique|Milieu d’une fourmi du désert sur le sable|terrestre
anatomy:1|Le coude relie le bras à l’avant-bras. Le genou relie la cuisse à la jambe.|Articulation entre épaule et poignet|coude|Articulation entre hanche et cheville|genou
philosophy:2|Une prémisse soutient une conclusion. Repère ce que l’auteur veut établir.|Dans « il pleut donc le sol reçoit de l’eau », rôle de « il pleut »|prémisse|Dans « il gèle donc il fait froid », rôle de « il fait froid »|conclusion
psychology:1|Retrouver une information sans support et identifier un élément déjà vu mobilisent la mémoire différemment.|Réciter de mémoire une liste sans indice|rappel libre|Identifier un mot déjà vu parmi cinq propositions|reconnaissance
history:2|La nature d’une source dépend de la question historique. Ici on étudie une expédition.|Carnet original tenu par un participant pendant le voyage|source primaire|Synthèse ultérieure comparant les carnets|source secondaire
geography:1|Les coordonnées angulaires se mesurent à partir de l’équateur ou du méridien d’origine.|Position à 12° sud|latitude|Position à 27° est|longitude
sociology:1|Une communauté peut établir des attentes et réagir à leur respect ou à leur violation.|Règle de prise de parole à tour de rôle|norme|Avertissement pour interruption|sanction
linguistics:2|Le sujet commande l’accord du verbe conjugué. Change le nombre pour le vérifier.|Fonction de « les élèves » dans « Les élèves lisent »|sujet|Nature de « lisent » dans cette phrase|verbe
economics:1|Un échange peut porter sur un objet matériel ou sur une prestation.|Cahier vendu|bien|Cours de dessin dispensé|service
finance:1|Un budget distingue les flux qui augmentent et diminuent la trésorerie.|Salaire encaissé|entrée|Loyer payé|sortie
law:1|Une règle peut autoriser une action ou l’imposer. Lis le verbe du règlement fictif.|« Chaque membre peut proposer une idée »|permission|« Chaque membre doit signer la feuille »|obligation
management:2|La planification distingue les tâches réalisables indépendamment des tâches liées par un préalable.|Imprimer la version finale après validation obligatoire|dépendance|Deux traductions indépendantes par deux équipes disponibles|parallélisme possible
accounting:1|Pour un atelier, les ventes constituent des produits et les consommations de la période des charges.|Vente habituelle de meubles fabriqués|produit|Électricité consommée par l’atelier|charge
entrepreneurship:1|Décris le problème vécu avant de choisir une manière de le résoudre.|Pouvoir lire le soir sans réseau électrique|besoin|Lampe solaire proposée pour lire|solution
computing:3|Une pile retire le dernier élément ajouté. Une file FIFO retire le premier.|Après insertion de A puis B, B sort en premier|pile|Après insertion de A puis B, A sort en premier|file FIFO
ai:3|Le type de signal disponible guide le choix de la méthode.|Prédire des classes à partir d’exemples étiquetés|supervisé|Regrouper par similarité sans étiquette|non supervisé
robotics:3|La cinématique relie positions articulaires et pose de l’outil.|Calculer la pose à partir des angles|directe|Chercher des angles pour une pose donnée|inverse
electronics:3|On distingue les représentations continues et les représentations à niveaux discrets.|Tension variant continûment pour représenter un son|analogique|Suite de mots binaires codant ce son|numérique
telecommunications:3|Échantillonner discrétise le temps. Quantifier discrétise les amplitudes.|Relever une valeur chaque milliseconde|échantillonnage|Arrondir chaque valeur à un niveau parmi 256|quantification
cybersecurity:3|Séparer identité et droits permet de vérifier chaque décision d’accès.|Vérifier l’identité déclarée|authentification|Décider si ce compte peut lire une fiche|autorisation"""

# Numeric practice uses exact answers. Each explanation includes a worked solution.
SCIENCE = """mathematics:1|Tu répartis 42 billes en 6 parts égales. Combien par part ?|billes|7|42 ÷ 6 = 7. Vérifie en multipliant 7 par 6.
mathematics:2|Un rectangle de largeur x et de longueur x + 3 a un périmètre de 30 cm. Trouve x.|cm|6|2(x + x + 3) = 30 donne 4x = 24, donc x = 6.
mathematics:4|Pour y′ = 2y et y(0) = 1, applique deux pas d’Euler explicite de taille 0,1. Estime y(0,2).||1.44|Chaque pas multiplie y par 1 + 0,1 × 2. On obtient 1,2 puis 1,44. Ce résultat est une approximation.
mathematics:5|Sur C([0,1]) muni de la norme uniforme, calcule la norme de la forme linéaire f ↦ ∫₀¹ 2x f(x) dx.||1|Pour une norme de f au plus égale à 1, la valeur absolue est majorée par ∫₀¹ 2x dx = 1. La fonction constante 1 atteint cette borne.
mathematics:6|Réfute la conjecture « n² + n + 41 est premier pour tout entier n positif ». Entre le plus petit n positif pour lequel cette expression est divisible par 41 et supérieure à 41.||40|41 doit diviser n(n+1). Comme 41 est premier, il divise un des facteurs. Le premier cas positif est n = 40 et la valeur est 41².
physics:1|Un vélo roule à 4 m/s pendant 7 secondes. Quelle distance parcourt-il ?|m|28|À vitesse constante, distance = vitesse × durée = 4 × 7 = 28 m.
physics:4|Un mobile à 3 m/s accélère uniformément à 2 m/s² pendant 4 s. Quelle distance parcourt-il ?|m|28|La vitesse finale vaut 11 m/s. La vitesse moyenne vaut (3 + 11)/2 = 7 m/s, donc la distance vaut 28 m.
physics:5|Un système possède deux niveaux non dégénérés d’énergies 0 et 6 J. Leurs poids statistiques respectifs sont 1 et 1/3. Quelle est l’énergie moyenne ?|J|1.5|La somme des poids vaut 4/3. Le niveau haut a donc une probabilité de 1/4. La moyenne vaut 6/4 J.
physics:6|Une théorie prédit exactement 12 s. Une mesure donne 12,6 s avec une incertitude type de 0,2 s. Combien d’incertitudes types séparent ces valeurs ?||3|L’écart normalisé vaut (12,6 − 12)/0,2 = 3. Contrôle les erreurs systématiques avant de conclure.
chemistry:1|On mélange 20 g de sable et 80 g de gravier sans perte. Quel pourcentage de la masse représente le sable ?|%|20|La masse totale est 100 g. Le sable en représente 20/100, soit 20 %.
chemistry:2|Dans l’écriture 3 CO₂, combien d’atomes d’oxygène sont représentés ?|atomes|6|Chaque molécule contient deux atomes d’oxygène. Le coefficient 3 multiplie ce nombre.
chemistry:4|Une courbe d’étalonnage suit A = 0,2 c + 0,05 avec c en mg/L. Dans la plage étalonnée, A vaut 0,65. Calcule c.|mg/L|3|Retire le signal de fond puis divise par la pente. (0,65 − 0,05)/0,2 = 3.
chemistry:5|Un modèle de décroissance du premier ordre prévoit une demi-vie de 5 min. La concentration initiale vaut 24 mmol/L. Quelle concentration reste après 15 min ?|mmol/L|3|Trois demi-vies se sont écoulées. Le modèle donne 24 × (1/2)³ = 3.
chemistry:6|Deux laboratoires publient des valeurs de 9,8 et 10,2 mg/L. Calcule leur écart absolu en pourcentage de leur moyenne.|%|4|La moyenne vaut 10 et l’écart vaut 0,4. Le rapport vaut 4 %. Pour juger la reproductibilité, il faut aussi connaître les incertitudes et le protocole.
biology:1|Dans un dessin, 3 arbres, 4 oiseaux et 5 pierres sont représentés. Combien y a-t-il d’êtres vivants ?|individus|7|Les arbres et les oiseaux sont vivants. On additionne 3 et 4.
biology:2|Dans un modèle mendélien simple, deux parents Aa transmettent indépendamment A ou a avec la même probabilité. Quelle est la probabilité du génotype aa ?||1/4|Chaque parent transmet a avec une probabilité de 1/2. Le produit donne 1/4.
biology:4|Une série de comptages d’oiseaux donne 4, 8, 5, 70 et 6. Calcule la médiane.|oiseaux|6|Trie les valeurs en 4, 5, 6, 8, 70. La troisième est 6. La valeur extrême influence davantage la moyenne.
biology:5|Dans un modèle écologique, les variations vérifient u suivant = 0,5u + 0,2v et v suivant = 0,5v. Pour u = 0 et v = 10 au départ, que vaut u après deux pas simultanés ?||2|Après un pas, (u,v) = (2,5). Au pas suivant, u vaut 0,5 × 2 + 0,2 × 5 = 2.
biology:6|Une condition est attribuée indépendamment à chaque parcelle parmi 12 parcelles. On observe 5 arbres par parcelle. Combien d’unités expérimentales indépendantes d’attribution compte-t-on ?|parcelles|12|L’attribution se fait par parcelle. Les 60 observations sont regroupées dans 12 unités. Les traiter comme 60 attributions serait une pseudoréplication.
astronomy:1|Le Soleil se lève à 6 h et se couche à 18 h 30 le même jour. Quelle est la durée du jour en heures décimales ?|h|12.5|18 h 30 moins 6 h donne 12 h 30. Une demi-heure vaut 0,5 h.
astronomy:4|Une image contient 980 comptes dans une ouverture de 20 pixels. Le fond est estimé à 9 comptes par pixel. Quel est le signal net ?|comptes|800|Le fond estimé vaut 20 × 9 = 180 comptes. Il reste 980 − 180 = 800 comptes.
astronomy:5|Une raie de longueur d’onde au repos 500 nm est observée à 650 nm. Calcule le décalage spectral z = (λ observée − λ au repos)/λ au repos.||0.3|Le rapport vaut 150/500 = 0,3. Il est sans unité.
astronomy:6|Deux modèles prédisent des positions (2, 5) et (3, 7). Les mesures sont (2, 6) avec erreurs indépendantes de même variance unitaire. Calcule χ² du second modèle moins χ² du premier.||1|Les sommes des carrés des résidus valent 2 et 1 respectivement pour le second et le premier modèle. La différence vaut 1. Ce seul écart ne prouve aucun modèle.
statistics:1|Les barres d’un graphique indiquent 4, 7 et 9 votes dans trois catégories exclusives couvrant tous les votes. Combien y a-t-il de votes ?|votes|20|Additionne les effectifs des trois catégories. 4 + 7 + 9 = 20.
statistics:4|Deux strates représentent 80 % et 20 % de la population. Leurs moyennes estimées valent 10 et 30. Estime la moyenne de la population.||14|Pondère par les parts de population. 0,8 × 10 + 0,2 × 30 = 14.
statistics:5|Dans un modèle hiérarchique normal, la moyenne de groupe a un a priori de moyenne 10 et variance 4. Sa mesure gaussienne vaut 15 avec variance 1. Calcule la moyenne a posteriori.||14|Les précisions sont 1/4 et 1. La moyenne pondérée vaut (10/4 + 15)/(1/4 + 1) = 14.
statistics:6|Sur trois blocs de validation disjoints de 10, 20 et 70 cas, on observe 1, 2 et 14 erreurs. Quel est le taux global d’erreur en pourcentage ?|%|17|Additionne les erreurs et les tailles. On obtient 17/100. Une moyenne simple des taux donnerait trop de poids aux petits blocs."""

TECHNOLOGY = """computing:4|Un correctif fait passer 9 tests auparavant en échec, mais casse 2 tests qui passaient. Sur 100 tests dont 85 réussissaient, combien passent maintenant ?|tests|92|85 + 9 − 2 = 92. Le gain net masque deux régressions à examiner.
computing:5|Sur 7 répliques, chaque écriture et chaque lecture mobilisent 5 répliques distinctes. Combien ont-elles au minimum en commun ?|répliques|3|Les deux ensembles ont au plus 7 éléments dans leur union. Leur intersection contient au moins 5 + 5 − 7 = 3 éléments. Les groupes 1 à 5 et 3 à 7 atteignent la borne.
computing:6|Un banc d’essai mesure les durées de A puis de B sur trois jeux appariés. A prend 12, 20 et 40 ms. B prend 8, 10 et 32 ms. Calcule la médiane des accélérations A/B.||1.5|Trie les rapports individuels 1,25 puis 1,5 puis 2. La médiane vaut 1,5. Diviser les médianes donnerait un autre indicateur.
ai:4|Un classifieur produit 30 vrais positifs, 10 faux positifs et 20 faux négatifs. Calcule son score F1 exact.||2/3|F1 = 2VP/(2VP + FP + FN) = 60/90. Les vrais négatifs ne participent pas à cette mesure.
ai:5|Une couche dense relie 32 entrées à 12 sorties, avec un biais par sortie. Combien de paramètres entraînables contient-elle ?|paramètres|396|Chaque sortie utilise 32 poids et un biais. On obtient 12 × 33 = 396.
ai:6|Une étude compare un modèle complet et sa variante sans attention sur trois graines appariées. Les scores en pourcentage sont 80, 84, 82 et respectivement 78, 85, 77. Quel est le gain moyen du modèle complet en points ?|points|2|Les différences sont 2, −1 et 5. Leur moyenne vaut 2 points. Un essai favorise la variante et trois essais ne suffisent pas à établir la robustesse.
robotics:4|Un régulateur calcule 3 fois la différence entre consigne et mesure, puis limite la sortie entre −10 et 10. Pour une consigne de 8 et une mesure de 3, quelle sortie applique-t-il ?||10|La commande brute vaut 3 × (8 − 3) = 15. La saturation la ramène à 10.
robotics:5|Un planificateur minimise distance + 4 × risque. Les chemins A, B et C ont pour couples (distance, risque) les valeurs (8, 3), (12, 1) et (17, 0). Quel est le coût minimal ?||16|Les coûts sont 20, 16 et 17. Le chemin B minimise ce critère.
robotics:6|En simulation, deux contrôleurs parcourent les mêmes quatre pistes. Leurs erreurs en cm sont A = (1, 4, 2, 5) et B = (2, 3, 2, 3). Sur quelle fraction des pistes B réduit-il strictement l’erreur ?||1/2|B gagne sur les pistes 2 et 4. L’égalité sur la piste 3 reste dans le dénominateur. On obtient 2/4.
electronics:4|Un instrument suit la loi lecture = 1,2 × valeur réelle + 0,3, en volts. Quelle valeur réelle correspond à une lecture de 3,9 V ?|V|3|Soustrais le décalage avant de corriger le gain. (3,9 − 0,3)/1,2 = 3 V.
electronics:5|Dans un modèle de liaison, le coefficient de réflexion vaut (R − Z)/(R + Z). Pour R = 75 Ω et Z = 50 Ω, calcule ce coefficient.||1/5|Le rapport vaut 25/125 = 1/5. Son signe est positif car la charge dépasse l’impédance caractéristique.
electronics:6|Une simulation prédit 1, 2 et 3 V. Les mesures donnent 1,1 puis 1,8 puis 3,3 V. Quelle est la moyenne des carrés des résidus ?|V²|7/150|Les carrés valent 0,01 puis 0,04 puis 0,09. Leur somme divisée par trois vaut 14/300 V². Cette mesure pénalise les grands écarts.
telecommunications:4|Trois flux de 8 Mbit/s chacun partagent une liaison. Les données utiles représentent 80 % du débit brut. Quel débit brut minimal faut-il pour ces flux utiles ?|Mbit/s|30|Le débit utile total vaut 24 Mbit/s. On résout 0,8 × débit brut = 24.
telecommunications:5|Un modèle radio idéal donne une puissance reçue inversement proportionnelle au carré de la distance. À 2 m elle vaut 36 µW. Quelle est sa valeur à 6 m ?|µW|4|La distance triple. La puissance est divisée par 3², soit 36/9 = 4 µW.
telecommunications:6|Deux essais enregistrent 3 pertes sur 100 paquets et 7 sur 400. Quel est le pourcentage de pertes sur l’ensemble des paquets ?|%|2|Regroupe les comptages avant de diviser. 10 pertes sur 500 donnent 2 %. La moyenne simple des taux surpondérerait le petit essai.
cybersecurity:4|Un audit fictif recense 18 comptes sans revue récente et 12 comptes sans responsable. Cinq figurent dans les deux listes. Combien de comptes distincts faut-il examiner ?|comptes|25|Additionne les effectifs puis retire le chevauchement compté deux fois. 18 + 12 − 5 = 25.
cybersecurity:5|Une politique simulée autorise la lecture si le compte est actif ET si le rôle est lecteur OU propriétaire, le compte actif étant obligatoire. Les trois indicateurs actif, lecteur et propriétaire sont booléens indépendants. Combien de configurations autorisent la lecture ?||3|La règle est actif ET (lecteur OU propriétaire). Lorsque actif vaut vrai, trois couples sur quatre satisfont le OU inclusif.
cybersecurity:6|Une étude autorisée sur journaux synthétiques compare deux détecteurs. Parmi 200 événements bénins identiques, A signale 16 fausses alertes et B en signale 10. Quelle est la baisse du taux de fausses alertes en points de pourcentage ?|points|3|Les taux sont 8 % et 5 %. Leur différence vaut 3 points. Il faut aussi évaluer les événements manqués pour comparer les détecteurs."""

ENGINEERING = """civil:2|Dans un modèle uniforme, une force axiale de 600 N se répartit sur 30 mm². Quelle est la contrainte moyenne en N/mm² ?|N/mm²|20|Divise la force par la section. 600/30 = 20 N/mm².
civil:3|Une poutre horizontale sans poids de 6 m repose sur deux appuis aux extrémités. Une force verticale de 90 N agit vers le bas à 2 m de la gauche. Quelle est la réaction verticale à droite ?|N|30|Équilibre les moments autour de la gauche. La réaction droite multipliée par 6 équilibre 90 × 2.
civil:4|Un règlement fictif de maquette impose un déplacement maximal égal à la portée divisée par 400. Pour une portée de 2 000 mm et un déplacement de 3,8 mm, quelle marge reste-t-il ?|mm|1.2|La limite fictive vaut 5 mm. Retire 3,8 mm pour obtenir 1,2 mm. Ce critère vaut uniquement pour cet exercice.
civil:5|Un calcul de flèche donne 8, 9 puis 9,25 mm sur trois maillages successifs. Si chaque incrément futur vaut le quart du précédent, quelle est la limite exacte en mm ?|mm|28/3|Les incréments forment une série géométrique de premier terme 1 et de raison 1/4. La limite est 8 + 1/(1 − 1/4) = 28/3. Vérifie cette hypothèse sur un maillage supplémentaire.
civil:6|Sur un lot de validation indépendant, les flèches mesurées valent 4, 6 et 8 mm. Le modèle prédit 5, 5 et 10 mm. Quelle est l’erreur absolue moyenne ?|mm|4/3|Les écarts absolus valent 1, 1 et 2. Leur moyenne est 4/3 mm. Cette moyenne ne décrit pas à elle seule le plus grand écart.
mechanical:2|Une force constante de 18 N déplace un objet de 5 m dans sa direction et son sens. Quel travail fournit-elle ?|J|90|La force est parallèle au déplacement. Le travail vaut 18 × 5 = 90 J.
mechanical:3|Un système fermé reçoit 800 J de chaleur et fournit 250 J de travail. Les énergies cinétique et potentielle restent constantes. Quelle est la variation d’énergie interne ?|J|550|Le travail fourni sort du système. Le bilan donne 800 − 250 = 550 J.
mechanical:4|Dans une transmission idéale, une roue de 15 dents tournant à 600 tr/min entraîne une roue de 45 dents. Quelle est la vitesse de sortie en valeur absolue ?|tr/min|200|Le même nombre de dents passe au contact par minute. La vitesse vaut 600 × 15/45 = 200 tr/min.
mechanical:5|Une simulation thermique prédit une hausse uniforme de 25 K. Le modèle mécanique donne une dilatation libre de 0,012 mm par mètre et par kelvin. Quel est l’allongement d’une barre de 2 m ?|mm|0.6|Transfère la variation thermique au modèle mécanique. Le produit 0,012 × 2 × 25 vaut 0,6 mm en dilatation libre.
mechanical:6|Lors de trois essais appariés, les amplitudes avant modification valent 8, 6 et 10 mm. Après modification elles valent 6, 3 et 9 mm. Quelle est la moyenne des réductions relatives en pourcentage ?|%|85/3|Calcule chaque réduction avec sa propre référence. Les taux sont 25 %, 50 % et 10 %. Leur moyenne vaut 85/3 %.
electrical:2|Un récepteur idéal absorbe 2,5 A sous une tension continue de 12 V. Quelle puissance absorbe-t-il ?|W|30|En régime continu, multiplie tension et courant. 12 × 2,5 = 30 W.
electrical:3|Un moteur absorbe 500 W et perd 75 W au total en régime permanent. Quel est son rendement en pourcentage ?|%|85|La puissance utile vaut 425 W. Le rendement vaut 100 × 425/500 = 85 %.
electrical:4|Dans un réseau fictif à l’équilibre, deux charges absorbent 30 et 45 MW. Les pertes valent 3 MW. Une centrale fournit 50 MW. Quelle puissance fournit la seule autre centrale ?|MW|28|La production totale doit couvrir 75 MW de consommation et 3 MW de pertes. Il manque 78 − 50 = 28 MW.
electrical:5|Un réseau simulé répartit 90 MW entre deux branches parallèles proportionnellement à leurs poids 2 et 3. Quel flux traverse la première branche ?|MW|36|Normalise les poids. La première branche reçoit 2/(2 + 3) du total, soit 36 MW.
electrical:6|Sur quatre périodes de validation, les erreurs de prévision signées du modèle valent −3, 1, 4 et −2 MW. Quelle est leur erreur quadratique moyenne, sans racine ?|MW²|7.5|Les carrés valent 9, 1, 16 et 4. La moyenne vaut 30/4 = 7,5 MW². Une moyenne signée nulle aurait masqué ces erreurs.
industrial:2|Une chaîne en régime établi comporte trois postes en série de capacités 24, 18 et 30 pièces par heure. Sans autre contrainte, quel est son débit maximal ?|pièces/h|18|Chaque pièce passe par les trois postes. Le plus lent limite le débit à 18 pièces par heure.
industrial:3|Un atelier dispose de 10 heures. Une pièce A demande 3 h et rapporte 8 points, une B demande 2 h et rapporte 5 points. Avec des quantités entières non négatives, quel est le score maximal ?|points|26|Pour 0, 1, 2 ou 3 pièces A, complète avec autant de B que possible. Les scores sont 25, 23, 26 et 24. Deux A et deux B donnent 26.
industrial:4|Sur 500 pièces, 20 ont un défaut de forme, 15 un défaut de couleur et 5 les deux. Quel pourcentage présente au moins un défaut ?|%|6|Compte les pièces affectées une seule fois. (20 + 15 − 5)/500 × 100 = 6 %.
industrial:5|Deux lignes parallèles alimentent un poste final. Leurs capacités sont 12 et 16 pièces/h et celle du poste final est 30 pièces/h. On peut ajouter 5 pièces/h à un seul des trois postes. Quel débit maximal peut-on atteindre en régime établi ?|pièces/h|30|Augmenter le poste final laisse les lignes à 28. Augmenter une ligne porte leur somme à 33, limitée ensuite à 30.
industrial:6|Dans un plan factoriel équilibré, activer A fait passer le rendement de 60 à 68 % sans B, et de 65 à 79 % avec B. Calcule la différence des effets de A, avec B moins sans B, en points.|points|6|L’effet avec B vaut 14 points et celui sans B vaut 8 points. Leur différence de 6 points suggère une interaction à vérifier par répétition.
architecture:2|Sur un plan à l’échelle 1/50, un mur mesure 7 cm. Quelle est sa longueur réelle en mètres ?|m|3.5|Multiplie 7 cm par 50. Les 350 cm obtenus correspondent à 3,5 m.
architecture:3|Un local rectangulaire de 12 m sur 8 m comprend une cour intérieure ouverte de 3 m sur 4 m. En négligeant les murs, quelle surface reste couverte ?|m²|84|Soustrais la cour à l’emprise totale. 12 × 8 − 3 × 4 = 84 m².
architecture:4|Dans une maquette, le cahier des charges fictif exige un passage libre de 100 cm. Une ouverture de 125 cm perd 8 cm de chaque côté. De combien dépasse-t-elle le minimum fictif ?|cm|9|La largeur libre vaut 125 − 16 = 109 cm. La marge de 9 cm concerne seulement cette consigne de maquette.
architecture:5|Un modèle simplifié donne la perte thermique par U × surface × écart de température. Pour U = 0,4 W/(m²·K), 50 m² et 15 K, quelle puissance est perdue ?|W|300|La conductance vaut 0,4 × 50 = 20 W/K. En multipliant par 15 K, on obtient 300 W.
architecture:6|Les mêmes quatre personnes testent deux plans. Les temps de parcours en secondes sont (60, 50, 70, 80) pour A et (55, 52, 60, 72) pour B. Quel est le gain moyen A moins B ?|s|5.25|Les différences appariées sont 5, −2, 10 et 8 s. La moyenne est 21/4 s. Alterner l’ordre des plans aiderait à contrôler l’effet d’apprentissage.
energy:2|Un convertisseur reçoit 240 J et en restitue 180 sous forme utile. Quel est son rendement en pourcentage ?|%|75|Le rapport utile sur reçu vaut 180/240 = 3/4, soit 75 %.
energy:3|Un réservoir idéal contient 5 kg de fluide de capacité thermique massique 4 kJ/(kg·K). Quelle énergie faut-il pour élever sa température de 12 K sans perte ni changement de phase ?|kJ|240|La capacité totale vaut 5 × 4 = 20 kJ/K. Multiplie par 12 K pour obtenir 240 kJ.
energy:4|Un atelier consommait 900 kWh pour 300 pièces et consomme désormais 1 000 kWh pour 400 pièces. Quelle est la baisse de consommation par pièce en kWh ?|kWh/pièce|0.5|Normalise chaque période par sa production. La consommation unitaire passe de 3 à 2,5 kWh, même si le total augmente.
energy:5|Sur une période, il faut livrer 100 kWh. La source A coûte 2 points par kWh et fournit au plus 60 kWh. B coûte 5 points par kWh sans plafond. Sans perte, quel est le coût minimal ?|points|320|Chaque kWh transféré de B vers A économise 3 points. Utilise donc 60 kWh de A et 40 de B. Le coût vaut 120 + 200 = 320 points.
energy:6|Un site pilote réduit sa consommation de 120 à 90 kWh. Un témoin comparable passe de 100 à 92 kWh. Estime l’économie supplémentaire du pilote en soustrayant la baisse du témoin de celle du pilote.|kWh|22|Le pilote économise 30 kWh et le témoin 8 kWh. La différence vaut 22 kWh. Une interprétation causale suppose notamment des tendances parallèles sans intervention."""

CASES = """medicine:2|Sur un schéma, le cœur propulse le sang dans les vaisseaux. Quel système est représenté ?|circulatoire|digestif|Le trajet décrit est celui du sang dans les vaisseaux.
medicine:3|Une étude suit 100 personnes initialement indemnes. Cinq cas nouveaux apparaissent en un an. Quelle mesure donne 5/100 sans perte de suivi ?|incidence cumulée|prévalence initiale|Seuls les nouveaux cas sur la période sont comptés.
medicine:4|Dans un dossier fictif, le champ température est vide. Que coder ?|donnée manquante|température normale|L’absence de mesure ne documente aucune valeur.
medicine:5|Deux études donnent la même estimation. À méthode et niveau de confiance identiques, quel intervalle indique la meilleure précision ?|de 4 à 6|de 1 à 9|Un intervalle plus étroit indique moins d’incertitude statistique, sans exclure un biais.
medicine:6|Une équipe choisit son critère principal après avoir vu les résultats. Comment présenter cette analyse ?|exploratoire|confirmatoire préspécifiée|Le choix dépend des observations. Une confirmation exige un test indépendant défini à l’avance.
pharmacy:1|Dans un catalogue pédagogique, deux boîtes ont le même nom mais des lots différents. Quel champ les distingue ?|numéro de lot|nom commun|Le lot permet de distinguer les séries de fabrication.
pharmacy:3|Une étude théorique décrit comment une molécule modifie la réponse d’un récepteur. Quel domaine traite cet effet ?|pharmacodynamie|pharmacocinétique|La dynamique étudie l’effet sur le système, la cinétique suit les quantités au cours du temps.
pharmacy:4|Une revue ne retrouve que les essais favorables, les autres étant restés inédits. Quel biais examiner ?|publication|arrondi|La probabilité de publication dépend ici du résultat.
pharmacy:5|Dans une courbe fictive sans usage clinique, un indice passe de 80 à 40 puis 20 en deux intervalles égaux. Quel modèle convient ?|fraction perdue constante|quantité perdue constante|Les différences changent mais chaque rapport vaut 1/2.
pharmacy:6|Une étude mesure dix fois le même échantillon. Que documente-t-elle directement ?|répétabilité technique|variabilité entre lots|Un seul lot ne permet aucune comparaison entre lots.
agronomy:2|Dans un relevé, la levée précède la floraison de 42 jours. Pour comparer deux cycles depuis la levée, quel repère choisir ?|jours après levée|numéro du champ|Un événement commun aligne les calendriers des deux parcelles.
agronomy:3|Un sol contient 40 % de sable et 35 % de limon. Le reste est de l’argile. Quelle part représente-t-elle ?|25 %|35 %|Les fractions totalisent 100 %. Soustrais 75 %.
agronomy:4|A produit 12 tonnes sur 4 ha et B 15 tonnes sur 6 ha. Quel rendement par hectare est supérieur ?|A|B|Compare 3 à 2,5 tonnes par hectare.
agronomy:5|Une carte de rendement présente une bande vide correspondant à une panne du capteur. Comment la représenter ?|zone sans mesure|rendement nul|Une panne crée une lacune dans la carte.
agronomy:6|Une pente crée un gradient marqué. Comment comparer deux variétés en contrôlant cet effet ?|tirage au sort dans chaque bloc homogène|une variété en haut et une en bas|Les blocs rapprochent les conditions et la randomisation sépare variété et position.
geology:2|Un cours d’eau ralentit et laisse du sable sur sa rive. Quel processus observe-t-on ?|dépôt|fusion|Le courant abandonne une partie des grains transportés.
geology:3|Deux affleurements sont séparés de 2 cm sur une carte au 1/25 000. Quelle distance horizontale cela représente-t-il ?|500 m|50 m|Deux centimètres représentent 50 000 cm sur le terrain.
geology:4|Deux sondages montrent des couches différentes. Comment décrire le contact tracé entre eux sans mesure intermédiaire ?|interpolation incertaine|observation directe|Seules les extrémités disposent ici de données directes.
geology:5|Deux repères s’éloignent à 3 cm par an. À vitesse constante, quel écart supplémentaire après un million d’années ?|30 km|300 km|Trois millions de centimètres valent trente kilomètres.
geology:6|Deux modèles prédisent les mêmes couches sur les sites déjà visités. Où chercher une observation discriminante ?|site de prédictions divergentes|site de prédictions identiques|Une divergence mesurable permet de départager les prédictions.
ecology:2|Dans la chaîne herbe, lapin, renard, quel est le consommateur primaire ?|lapin|renard|Le lapin consomme directement le producteur végétal.
ecology:3|Une population fermée compte 80 individus, puis 12 naissances et 7 décès. Quel est le nouvel effectif ?|85|99|Ajoute les naissances et retire les décès.
ecology:4|On observe 12 oiseaux en 2 heures puis 20 en 5 heures. Quelle séance donne le plus d’observations par heure ?|première|seconde|Les taux sont 6 et 4 observations par heure. Ils ne mesurent pas seuls l’abondance réelle.
ecology:5|Un modèle donne N suivant = N + 0,2N(1 − N/100). Si N vaut 100, quelle est la variation ?|0|20|Le facteur entre parenthèses s’annule à la capacité du modèle.
ecology:6|Un seul lac est observé à 50 dates. Combien de lacs indépendants représentent ces données ?|1|50|La répétition temporelle ne multiplie pas les sites.
anatomy:2|À quel système appartiennent les bronches ?|respiratoire|urinaire|Elles conduisent l’air dans les poumons.
anatomy:3|Lequel est le plus proximal sur le membre supérieur, le coude ou le poignet ?|coude|poignet|Proximal signifie plus proche de la racine du membre.
anatomy:4|Une coupe sépare les parties antérieure et postérieure. Quel est son plan ?|frontal|sagittal|Le plan sagittal sépare gauche et droite.
anatomy:5|Deux membres ont hérité du même plan osseux ancestral mais servent à des fonctions différentes. Quelle relation décrit cette origine ?|homologie|simple ressemblance fonctionnelle|Le critère donné est la filiation commune.
anatomy:6|Deux observateurs annotent chacun les mêmes 40 images. Pour évaluer leur accord, quelles données conserver ?|les annotations appariées par image|les seuls totaux par observateur|Des totaux égaux peuvent masquer des désaccords image par image.
philosophy:1|Dans « je préfère ce trajet car il est plus court », quel élément justifie le choix ?|sa longueur moindre|la préférence elle-même|La raison suit ici le mot car.
philosophy:3|« Cette décision est juste » relève principalement de quel type de jugement ?|normatif|descriptif quantitatif|Le terme juste exprime une évaluation selon une norme.
philosophy:4|Une règle répartit les livres selon les besoins des élèves. Quelle information permet de vérifier son application ?|les besoins et les attributions|le nombre total de pages|Il faut comparer les distributions au critère annoncé.
philosophy:5|Si P implique Q et si Q est faux, que peut-on déduire en logique classique ?|P est faux|P est vrai|Un P vrai imposerait Q. Ce raisonnement est le modus tollens.
philosophy:6|Une thèse affirme que toute décision libre est réfléchie. Quel cas la réfuterait ?|libre et irréfléchie|réfléchie et non libre|Cherche une situation où la condition est vraie et la conséquence fausse.
psychology:2|Une conséquence rend un comportement plus fréquent. Quel terme décrit sa fonction ?|renforcement|punition|La définition fonctionnelle dépend de la hausse de fréquence observée.
psychology:3|Garder plusieurs chiffres en tête tout en les réordonnant sollicite surtout quelle mémoire ?|mémoire de travail|mémoire sensorielle seule|Il faut maintenir et manipuler les informations.
psychology:4|Une enquête trouve une corrélation entre sommeil et notes sans intervention. Que démontre-t-elle directement ?|association|causalité certaine|Des variables tierces peuvent expliquer une partie du lien.
psychology:5|Une échelle donne des résultats proches à deux passations en conditions stables. Quelle propriété examine-t-on ?|fidélité test-retest|validité de contenu|On examine la stabilité temporelle. La couverture du concept demande une autre analyse.
psychology:6|Deux groupes passent des tests différents dans des salles différentes. Comment isoler l’effet du test ?|répartir chaque test dans les deux salles par tirage au sort|augmenter les effectifs sans modifier la répartition|Le premier plan permet de distinguer les effets de la salle et du test.
history:1|Un témoin naît en 1902 et publie en 1930. Quel événement vient en premier ?|naissance|publication|1902 précède 1930 sur la même échelle chronologique.
history:3|Comparer les interprétations successives des historiens sur une révolution relève de quelle démarche ?|historiographie|datation matérielle|L’objet étudié est la manière dont l’histoire a été écrite.
history:4|Quel élément permet de retrouver précisément un feuillet dans un fonds ?|cote et numéro de feuillet|sujet général|La cote identifie le dossier et le numéro localise la pièce.
history:5|Deux recensements ont des définitions différentes de la ville. Que faire avant de comparer leurs taux urbains ?|harmoniser les définitions|classer les taux bruts|Une différence de classement peut créer une évolution apparente.
history:6|Deux journaux recopient la même dépêche. Combien de témoignages originaux indépendants ces copies ajoutent-elles à la dépêche ?|0|2|La diffusion augmente, mais les copies dérivent de la même source.
geography:2|Une région de 200 km² compte 10 000 habitants. Quelle est sa densité ?|50 habitants/km²|200 habitants/km²|Divise la population par la superficie.
geography:3|Deux points du plan ont pour coordonnées en km (0,0) et (3,4). Quelle est leur distance à vol d’oiseau ?|5 km|7 km|La racine de 3² + 4² vaut 5.
geography:4|Dans un SIG, quelle opération associe chaque école ponctuelle au district qui la contient ?|jointure spatiale|tri alphabétique|La relation recherchée est l’inclusion du point dans un polygone.
geography:5|Une interpolation normalise les poids inverses des distances. Deux stations sont à 1 et 3 km. Quel poids reçoit la plus proche ?|3/4|1/4|Le poids brut 1 est divisé par 1 + 1/3.
geography:6|Pour tester la généralisation à une région inconnue, quelle validation est la plus directe ?|réserver une région entière|dupliquer les sites étudiés|La séparation géographique limite la proximité entre apprentissage et test.
sociology:2|Une école transmet des règles communes aux nouveaux élèves. Quel processus illustre-t-elle ?|socialisation|migration|Les élèves apprennent les normes du groupe.
sociology:3|Deux personnes ont des métiers différents mais des liens avec les mêmes groupes. Quel regard privilégie ces liens ?|analyse des réseaux|classement par métier seul|Le réseau décrit les relations entre acteurs.
sociology:4|Sur 400 personnes sollicitées, 120 répondent. Quel est le taux de réponse ?|30 %|70 %|120/400 vaut 0,30. La représentativité reste à vérifier.
sociology:5|Deux traductions d’un questionnaire utilisent des notions différentes de famille. Quel contrôle privilégier ?|équivalence des concepts|égalité du nombre de pages|La comparaison exige que les questions mesurent une notion comparable.
sociology:6|Les entretiens contredisent les résultats d’une enquête. Que faire pour analyser cette divergence ?|comparer les échantillons et les formulations|écarter automatiquement les entretiens|La triangulation examine les conditions de production de chaque résultat.
linguistics:1|Dans le mot français « chat », combien de lettres forment le groupe initial « ch » ?|deux|une|Deux lettres peuvent représenter un seul son.
linguistics:3|Pain et bain diffèrent par un seul son initial et ont des sens distincts. Quel test illustrent-ils ?|paire minimale|synonymie|La substitution d’un seul phonème distingue les deux formes.
linguistics:4|Dans « elle voit Paul avec des jumelles », quel groupe permet deux rattachements syntaxiques ?|avec des jumelles|elle|Le groupe peut préciser le moyen de voir ou caractériser Paul.
linguistics:5|Un mot apparaît 20 fois dans 1 000 mots et 30 fois dans 3 000 mots. Dans quel corpus est-il relativement plus fréquent ?|premier|second|Les fréquences normalisées sont 2 % et 1 %.
linguistics:6|Pour évaluer un modèle sur des voix inédites, que faut-il séparer entre apprentissage et test ?|les locuteurs|uniquement les noms de fichiers|Des enregistrements différents peuvent provenir du même locuteur.
economics:2|À un prix donné, 120 unités sont demandées et 90 offertes. Quelle est la demande excédentaire ?|30 unités|210 unités|Soustrais l’offre de la demande à ce prix.
economics:3|La production nominale augmente de 10 % et le déflateur de 10 %. Quelle est la croissance réelle ?|0 %|10 %|Le rapport des deux facteurs vaut 1,10/1,10 = 1.
economics:4|Un indice passe de 80 à 100. Quel est son taux de variation ?|25 %|20 %|La hausse de 20 se rapporte à la base de 80.
economics:5|Dans une régression y = 4 + 2x, de combien varie la prédiction si x augmente de 3 ?|6|10|L’ordonnée à l’origine disparaît dans la différence entre prédictions.
economics:6|Une évaluation par différences de différences suppose une évolution parallèle sans réforme. Quel examen préalable est pertinent ?|comparer les tendances avant réforme|comparer les seuls niveaux finaux|Les trajectoires antérieures peuvent révéler une incompatibilité avec cette hypothèse sans la prouver.
finance:2|Dans un exercice fictif, 100 jetons gagnent 5 % simples par période pendant deux périodes. Quel est le total ?|110|110,25|Chaque période ajoute 5 jetons sur la base initiale.
finance:3|Deux gains fictifs de 4 et 10 points sont équiprobables. Quelle est leur espérance ?|7|14|Pondère chaque gain par 1/2.
finance:4|Dans un modèle fictif, 121 points reçus dans deux périodes sont actualisés à 10 % par période. Quelle valeur présente obtient-on ?|100|101|La valeur présente est 121 divisé par 1,1 au carré.
finance:5|Deux séries ont la même moyenne. A vaut toujours 5 et B alterne entre 0 et 10. Laquelle a la plus grande variance ?|B|A|La série constante a une variance nulle.
finance:6|Pour simuler une prévision à la date t, quelles observations peut-on employer pour ajuster le modèle ?|celles déjà disponibles à t|les valeurs révisées publiées après t|Une publication ultérieure introduirait de l’information future.
law:2|Dans une cité fictive, le conseil adopte les règles et le tribunal tranche les litiges. Qui statue sur une contestation ?|tribunal|conseil|Le texte fictif attribue cette compétence au tribunal.
law:3|Un règlement imaginaire exige deux signatures et une date. Un dossier daté ne porte qu’une signature. Quelle condition manque ?|seconde signature|date|Les conditions sont cumulatives.
law:4|Dans un jeu, la région A exige un badge et B une invitation. Un visiteur se rend en B. Quelle règle locale appliquer ?|invitation|badge|Le lieu indiqué dans le cas détermine la règle fictive pertinente.
law:5|Deux chartes fictives accordent respectivement 5 jours et 8 jours pour répondre, selon le même décompte. Quel est l’écart ?|3 jours|13 jours|Compare les délais en soustrayant 5 de 8.
law:6|Pour étudier l’évolution d’un article fictif, quelle archive permet de reconstituer les modifications ?|versions datées avec amendements|dernière version seule|Comparer les versions permet de situer chaque changement dans le temps.
management:1|Deux membres rédigent la même partie et personne ne relit. Quelle action traite directement le problème ?|attribuer rédaction et relecture|changer la police|Des responsabilités explicites couvrent les deux tâches.
management:3|Une équipe peut décider de ses propres horaires sans accord central. Quel principe cette décision illustre-t-elle ?|décentralisation|centralisation intégrale|Le pouvoir de décision sur les horaires est confié au niveau local.
management:4|A dure 2 jours. B et C commencent ensuite en parallèle et durent 3 et 5 jours. Quelle durée minimale pour tout terminer ?|7 jours|10 jours|Après A, la branche la plus longue fixe la fin. On calcule 2 + 5.
management:5|Deux stratégies donnent respectivement (8, 2) et (5, 4) points selon le scénario. Laquelle maximise le minimum garanti ?|seconde|première|Les minima sont 2 et 4. Le critère privilégie le plus élevé.
management:6|Un changement est attribué par équipe. Vingt équipes comptent chacune dix membres. Combien d’unités d’attribution y a-t-il ?|20|200|L’équipe entière reçoit la même condition.
accounting:2|Dans un journal équilibré, le débit total vaut 350 et les crédits enregistrés valent 200. Quel crédit manque ?|150|550|Les deux colonnes doivent atteindre le même total.
accounting:3|Dans un bilan simplifié, actifs = dettes + capitaux propres. Les actifs valent 500 et les dettes 320. Quels sont les capitaux propres ?|180|820|Retranche les dettes des actifs.
accounting:4|Pour rechercher des ventes livrées mais non enregistrées, quel point de départ convient ?|bons de livraison vers le journal|journal vers les bons uniquement|Une livraison omise du journal peut être repérée en partant des justificatifs de livraison.
accounting:5|Une convention fictive répartit un coût de 900 points uniformément sur trois exercices sans valeur résiduelle. Quelle charge annuelle obtient-on ?|300|900|La répartition linéaire donne 900/3.
accounting:6|Un changement de définition des charges intervient à mi-série. Que documenter avant une comparaison temporelle ?|rupture de méthode et retraitements|couleur des graphiques|Une variation peut provenir du mode de mesure.
entrepreneurship:2|Un objet vendu 15 points a un coût variable de 9 points. Quelle est sa contribution aux coûts fixes ?|6 points|24 points|Le prix moins le coût variable donne la marge unitaire sur coût variable.
entrepreneurship:3|Une plateforme facture un montant mensuel fixe pour maintenir l’accès. Quel modèle décrit cette recette ?|abonnement|vente ponctuelle|La facturation récurrente suit la durée d’accès.
entrepreneurship:4|Une activité fictive supporte 120 points de coûts fixes et dégage 8 points par vente après coûts variables. Combien de ventes couvrent les coûts fixes ?|15|12|Divise 120 par 8 pour obtenir le seuil d’équilibre.
entrepreneurship:5|Une équipe veut mesurer l’adoption durable de sa nouveauté. Quel indicateur est le plus direct ?|utilisateurs encore actifs après un mois|affichages du premier jour|Une mesure de rétention suit l’usage au-delà de la découverte.
entrepreneurship:6|Pour isoler l’effet d’un nouveau message, quel protocole est le plus pertinent ?|répartir aléatoirement deux messages au même moment|changer le message et le prix simultanément pour tous|Le premier protocole limite les différences systématiques entre groupes et conserve le prix."""

TARGETS = {r['id']: r for r in curriculum()['targets']}
PAIRS = {t: fields for t, *fields in (line.split('|') for line in DATA.splitlines())}


def bank(seed=0):
    for line in SCIENCE.splitlines() + TECHNOLOGY.splitlines():
        t, q, unit, answer, note = line.split('|')
        yield t, q, [], unit, answer, note
    rng = random.Random(seed)
    for t, (note, q, a, other, b) in PAIRS.items():
        for question, answer in [(q, a), (other, b)]:
            options = [a, b]
            rng.shuffle(options)
            yield t, question, options, '', answer, note
    for t in tech.LESSONS:
        item, answer, lesson = tech._exercise(t, seed)
        yield t, item['question'], item['options'], item['unit'], answer, lesson['explanation']
    seen = set()
    for row in generate()['train']:
        if row['target'] not in seen:
            seen.add(row['target'])
            yield row['target'], row['prompt'], [], row['unit'], row['expected'], row['answer']

    for line in ENGINEERING.splitlines():
        t, q, unit, answer, note = line.split('|')
        yield t, q, [], unit, answer, note


    for line in CASES.splitlines():
        t, q, answer, distractor, note = line.split('|')
        options = [answer, distractor]
        rng.shuffle(options)
        yield t, q, options, '', answer, note


def questions(seed=0):
    for t, q, options, unit, answer, note in bank(seed):
        public = dict(target=t, question=q, options=options, unit=unit)
        yield dict(public, id=sha(public)), answer, note


def correct(value, answer, options):
    if not isinstance(value, str) or len(value) > 128:
        return False
    if options:
        return value.strip().casefold() == answer.casefold()
    import re
    if not re.fullmatch(r'-?[0-9]{1,24}(?:[.,][0-9]{1,24}|/[1-9][0-9]{0,23})?', value.strip()):
        return False
    return Fraction(value.replace(',', '.')) == Fraction(answer)


def score(replies):
    rows = list(questions())
    if type(replies) is not dict or replies.keys() - {p['id'] for p, _, _ in rows}:
        raise ValueError('Réponses ou identifiants inconnus')
    failed = [p['id'] for p, a, _ in rows if not correct(replies.get(p['id']), a, p['options'])]
    return dict(total=len(rows), passed=len(rows)-len(failed), missing=len(rows)-len(replies),
                failed=failed, practice_only=True, mastery_certified=False)


def review(records):
    """Quarantine local candidates. Never execute content or promote it automatically."""
    pending = {}
    if type(records) is not list:
        raise ValueError('Liste attendue')
    for r in records:
        if (type(r) is not dict or set(r) != {'target','source','text'}
                or not all(isinstance(v,str) and 0 < len(v.strip()) <= 12000 for v in r.values())
                or r['target'] not in TARGETS):
            raise ValueError('Ressource invalide')
        key = sha([r['target'], ' '.join(r['text'].split())])
        item = pending.setdefault(key, dict(target=r['target'], text=r['text'], sources=[], status='à vérifier'))
        if r['source'] not in item['sources']:
            item['sources'].append(r['source'])
    return pending


def quiz(target):
    rows = [(p,a,n) for p,a,n in questions() if p['target']==target]
    if not rows:
        raise ValueError('Cible sans exercice disponible')
    for p,a,n in rows:
        print(p['question'], *p['options'], p['unit'], sep='  ')
        for attempt in range(2):
            if correct(input('Réponse sans unité > '), a, p['options']):
                print('Correct.', n)
                break
            if attempt:
                print('Réponse attendue :', a, p['unit'], n)
            else:
                print('Vérifie ton choix.' if p['options'] else
                      'Vérifie les données et le calcul. Une fraction exacte est acceptée.')


def summary():
    covered = {p['target'] for p,_,_ in questions()}
    return dict(targets=len(TARGETS), covered=sorted(covered), remaining=len(TARGETS)-len(covered),
                disciplines=len({TARGETS[t]['discipline'] for t in covered}), mastery_certified=False)


def learning_plan(replies):
    """Select the first unresolved prerequisite in each discipline."""
    report = score(replies)
    grouped = {}
    for p, _, _ in questions():
        grouped.setdefault(p['target'], []).append(p['id'])
    next_steps = {}
    for t, meta in TARGETS.items():
        ids = grouped[t]
        errors = [i for i in ids if i in replies and i in report['failed']]
        pending = [i for i in ids if i not in replies]
        if errors or pending:
            next_steps.setdefault(meta['discipline'], dict(
                target=t, action='réviser' if errors else 'essayer',
                questions=errors or pending, prerequisite=meta['prerequisite']))
    return dict(score=report, next_steps=next_steps)


def reserved(replies=None):
    """Only numeric values, in the requested unit. Never export reference answers."""
    rows = generate()['holdout']
    public = [dict(id=r['id'], target=r['target'], question=r['prompt'], unit=r['unit'])
              for r in rows]
    if replies is None:
        return public
    if type(replies) is not dict or replies.keys() - {p['id'] for p in public}:
        raise ValueError('Identifiants hors épreuve')
    by_target = {}
    for r in rows:
        stats = by_target.setdefault(r['target'], dict(total=0, passed=0, missing=0))
        stats['total'] += 1
        stats['missing'] += int(r['id'] not in replies)
        stats['passed'] += int(correct(replies.get(r['id']), r['expected'], []))
    return dict(total=len(rows), answered=len(replies), by_target=by_target,
                passed=sum(v['passed'] for v in by_target.values()),
                model_execution_verified=False, mastery_certified=False)


def references(target, fetch=None):
    """Retrieve bibliographic candidates only. Titles are untrusted metadata."""
    import urllib.parse
    import urllib.request
    if target not in TARGETS:
        raise ValueError('Objectif inconnu')
    meta = TARGETS[target]
    query = meta['discipline'] + ' ' + meta['target']
    if fetch is None:
        def fetch(url):
            with urllib.request.urlopen(url, timeout=10) as response:
                raw = response.read(1000001)
                if len(raw) > 1000000:
                    raise ValueError('Réponse trop volumineuse')
                return json.loads(raw)
    endpoints = {
        'Crossref': 'https://api.crossref.org/works?' + urllib.parse.urlencode(
            {'query.bibliographic':query, 'rows':5, 'select':'DOI,title'}),
        'OpenAlex': 'https://api.openalex.org/works?' + urllib.parse.urlencode(
            {'search':query, 'per_page':5, 'select':'doi,title'})}
    records, errors = [], []
    for source, url in endpoints.items():
        try:
            data = fetch(url)
            rows = data['message']['items'] if source == 'Crossref' else data['results']
            if not isinstance(rows, list):
                raise ValueError('Format inconnu')
            for row in rows[:5]:
                if not isinstance(row, dict):
                    continue
                doi = row.get('DOI') or row.get('doi')
                title = row.get('title')
                if isinstance(title, list):
                    title = next(iter(title), None)
                if not isinstance(doi, str) or not isinstance(title, str):
                    continue
                doi = doi.strip().lower().removeprefix('https://doi.org/')
                if (doi.startswith('10.') and '/' in doi and len(doi) < 300
                        and title.strip() and len(title) <= 2000):
                    records.append(dict(target=target, source=source,
                                        text=doi+' — '+title.strip()))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append([source, type(exc).__name__])
    return dict(query=query, candidates=review(records), errors=errors,
                verified=False, training_authorized=False)


def check_extensions():
    ids = [line.split('|')[0] for line in CASES.splitlines()]
    assert len(ids) == len(set(ids)) == 90
    assert set(summary()['covered']) == set(TARGETS) and len(TARGETS) == 216
    assert len(learning_plan({})['next_steps']) == 36
    complete = {p['id']:a for p,a,_ in questions()}
    assert not learning_plan(complete)['next_steps']
    for p,a,_ in questions():
        if p['target'] in ids:
            wrong = next(v for v in p['options'] if v != a)
            assert not correct(wrong,a,p['options'])
    p = next(p for p,_,_ in questions() if p['target']=='law:4')
    complete[p['id']] = ''
    assert learning_plan(complete)['next_steps']['law']['target'] == 'law:4'
    public = reserved()
    assert public and len(public) == len({p['id'] for p in public})
    assert all(set(p)=={'id','target','question','unit'} for p in public)
    assert not {p['question'] for p in public}.intersection(p['question'] for p,_,_ in questions())
    assert reserved({})['passed'] == 0
    keys = {r['id']:r['expected'] for r in generate()['holdout']}
    assert reserved(keys)['passed'] == len(public)
    def fixture(url):
        if 'crossref' in url:
            return {'message':{'items':[{'DOI':'10.1234/TEST','title':['Étude']}]}}
        return {'results':[{'doi':'https://doi.org/10.1234/test','title':'Étude'}]}
    result = references('history:4', fixture)
    assert not result['errors'] and len(result['candidates']) == 1
    assert len(next(iter(result['candidates'].values()))['sources']) == 2
    assert len(references('history:4', lambda url: {})['errors']) == 2


def test():
    check_extensions()
    assert len(PAIRS)==30 and summary()['disciplines']==36
    science = {t for t, r in TARGETS.items() if r['family'] == 'fundamentals'}
    assert len(science) == 36 and science <= set(summary()['covered'])
    assert len(SCIENCE.splitlines()) == 27
    assert correct('1,44', '36/25', []) and not correct('1/0', '1', [])
    technology = {t for t, r in TARGETS.items() if r['family'] == 'technology'}
    assert len(technology) == 36 and technology <= set(summary()['covered'])
    expected = {t for t in technology if TARGETS[t]['level'] >= 4}
    ids = [line.split('|')[0] for line in TECHNOLOGY.splitlines()]
    assert len(ids) == len(expected) == 18 and set(ids) == expected
    engineering = {t for t, r in TARGETS.items() if r['family'] == 'engineering'}
    assert len(engineering) == 36 and engineering <= set(summary()['covered'])
    expected = {t for t in engineering if TARGETS[t]['level'] >= 2}
    ids = [line.split('|')[0] for line in ENGINEERING.splitlines()]
    assert len(ids) == len(expected) == 30 and set(ids) == expected
    for seed in range(10):
        rows = list(questions(seed))
        assert len(rows)==len({p['id'] for p,_,_ in rows})
        for p,a,n in rows:
            assert n and p['target'] in TARGETS and correct(a,a,p['options'])
            assert not correct('',a,p['options'])
            if p['options']:
                assert a in p['options'] and sum(correct(x,a,p['options']) for x in p['options'])==1
    answers = {p['id']:a for p,a,_ in questions()}
    assert score(answers)['passed']==len(answers) and score({})['passed']==0
    r = dict(target='civil:1', source='A', text='Exemple')
    assert next(iter(review([r,dict(r,source='B')]).values()))['sources']==['A','B']
    for fn,arg in [(review,[dict(r,target='?')]),(score,{'?':'a'})]:
        try:
            fn(arg)
        except ValueError:
            continue
        raise AssertionError('Entrée invalide acceptée')
    return dict(seeds=10, questions=len(answers), **summary())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for flag in ('test','questions','experiment','holdout'):
        group.add_argument('--'+flag, action='store_true')
    for flag in ('quiz','score','review','plan','evaluate','discover'):
        group.add_argument('--'+flag)
    args = parser.parse_args()
    if args.experiment:
        print("Expérience virtuelle. À distance fixe de 120 m, que devient la durée si la vitesse double ?")
        prediction = input("Prévision pour 6 m/s en secondes, sachant que 3 m/s donne 40 s > ")
        for speed in (3, 6, 12):
            print(speed, 'm/s →', 120 // speed, 's')
        print('Prévision correcte.' if correct(prediction, '20', []) else 'Reprends le calcul avec 120 ÷ 6.')
        print('À distance fixe, t = d/v. Doubler la vitesse constante divise la durée par deux.')
    elif args.quiz:
        quiz(args.quiz)
    else:
        if args.test:
            result = test()
        elif args.discover:
            result = references(args.discover)
        elif args.holdout:
            result = reserved()
        elif args.evaluate or args.plan:
            data = json.loads(Path(args.evaluate or args.plan).read_text(encoding='utf8'))
            result = reserved(data) if args.evaluate else learning_plan(data)
        elif args.questions:
            result = [p for p,_,_ in questions()]
        elif args.score or args.review:
            data = json.loads(Path(args.score or args.review).read_text(encoding='utf8'))
            result = score(data) if args.score else review(data)
        else:
            result = summary()
        print(json.dumps(result, ensure_ascii=False, indent=2))
