"""Separate local tools page; scripts and styles served by the existing API."""
HTML="""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SUPER PROFESSEUR · Outils</title><link rel="stylesheet" href="/workspace.css"></head>
<body><main><header><a href="/">← Atelier pédagogique</a><p class="eyebrow">PROFESSOR WORKSPACE</p><h1>Les outils du professeur</h1>
<p>Calcul exact, unités de mesure et rédaction de code. Aucun moteur neuronal ni exécution de code requis.</p><label for="energy-mode">Profil énergétique des animations</label><select id="energy-mode"><option value="auto">Automatique</option><option value="eco">Économie</option><option value="balanced">Équilibré</option><option value="performance">Performance</option></select><output id="energy-status" aria-live="polite"></output></header>
<nav aria-label="Outils"><a href="#infinity-control">Ressources</a><a href="#infinity-compute">Calcul contrôlé</a><a href="#calcul">Calculatrice</a><a href="#mesures">Mesures</a><a href="#code">Éditeur</a><a href="#board">Tableau blanc</a><a href="#plot">Fonctions</a><a href="#geometry">Géométrie</a><a href="#physics">Physique</a><a href="#technical">Dessin technique</a><a href="#studio3d">Espace 3D</a><a href="#assembly3d">Assemblages 3D</a><a href="#trajectory">Trajectoires</a><a href="#precision">Coupes techniques</a><a href="#optics">Optique</a><a href="#chemistry">Chimie</a><a href="#biology">Biologie</a><a href="#scientific-data">Données</a><a href="#document-studio">Documents</a><a href="#research-studio">Recherche</a><a href="#bibliography">Publications</a></nav>
<div class="workspace">
<section id="infinity-control"><h2>T. INFINITY · Ressources et sauvegardes</h2><p>Diagnostic du serveur local, recommandations de ressources et sauvegardes manuelles. Les recommandations ne limitent pas encore les processus du système.</p><button id="resource-refresh" type="button">Actualiser les ressources</button><output id="resource-status" aria-live="polite">Diagnostic en attente.</output><output id="offline-status" aria-live="polite">Vérification du mode hors ligne…</output><h3>Sauvegarde de travail</h3><p>Inclure les brouillons valides de votre choix. Aucun poids neuronal ni synchronisation automatique. Le fichier exporté n’est pas chiffré.</p><label><input id="backup-document" type="checkbox" checked> Rapport scientifique</label><label><input id="backup-research" type="checkbox"> Dossier de recherche</label><button id="backup-export" type="button">Exporter la sauvegarde</button><label for="backup-import">Restaurer une sauvegarde JSON (600 000 octets maximum)</label><input id="backup-import" type="file" accept=".json,application/json"><output id="backup-status" aria-live="polite"></output></section>
<section id="infinity-compute"><h2>T. INFINITY · Calcul local contrôlé</h2><p>Une tâche active à la fois, quatre maximum en cours ou en attente. Annulation des tâches en attente seulement. Résultats temporaires, sans réseau ni GPU.</p><label for="compute-kind">Opération</label><select id="compute-kind"><option value="sum">Somme</option><option value="sum_squares">Somme des carrés</option><option value="benchmark">Benchmark CPU</option><option value="footprint">Empreinte des ressources</option></select><label for="compute-values">Entiers séparés par des virgules (256 maximum)</label><input id="compute-values" value="1,2,3" maxlength="3200"><label for="compute-iterations">Itérations du benchmark</label><input id="compute-iterations" type="number" min="1" max="30" value="5"><button id="compute-submit" type="button">Lancer la tâche</button><label for="compute-task">Tâche de cette session</label><select id="compute-task"><option value="">Aucune tâche</option></select><div class="board-actions"><button id="compute-refresh" type="button" disabled>Actualiser</button><button id="compute-cancel" type="button" disabled>Annuler si en attente</button></div><output id="compute-status" aria-live="polite"></output></section><section id="calcul"><h2>Calculatrice exacte</h2><p>Entiers, décimaux ou fractions. Puissance entière de −12 à 12.</p>
<form id="calc-form"><label for="left">Premier nombre</label><input id="left" value="3/4" maxlength="80" required>
<label for="operation">Opération</label><select id="operation"><option value="add">Addition +</option><option value="sub">Soustraction −</option><option value="mul">Multiplication ×</option><option value="div">Division ÷</option><option value="pow">Puissance ^</option></select>
<label for="right">Deuxième nombre</label><input id="right" value="1/6" maxlength="80" required><button>Calculer</button></form><output id="calc-result" aria-live="polite"></output></section>
<section id="mesures"><h2>Tableau de mesures</h2><p>Conversion exacte dans une même famille. Les températures sont absolues, pas des écarts.</p>
<form id="convert-form"><label for="family">Famille</label><select id="family" required></select><label for="measure-value">Valeur</label><input id="measure-value" value="1" maxlength="80" required>
<div class="pair"><div><label for="source">De</label><select id="source" required></select></div><div><label for="target">Vers</label><select id="target" required></select></div></div><button id="convert-button" disabled>Convertir</button></form>
<output id="convert-result" aria-live="polite"></output><details><summary>Référence : facteurs et décalages</summary><p>Valeur de référence = valeur × facteur + décalage.</p><div class="table-wrap"><table><thead><tr><th>Unité</th><th>Facteur</th><th>Décalage</th></tr></thead><tbody id="unit-table"></tbody></table></div></details></section>
<section id="code"><h2>Éditeur de code et de texte</h2><p>Écriture locale uniquement. Le code n’est jamais exécuté ni envoyé au serveur.</p>
<label for="filename">Nom du fichier</label><input id="filename" value="main.py" maxlength="100">
<div class="editor-tools"><button id="indent-code" type="button">Indenter +4</button><button id="dedent-code" type="button">Désindenter</button><button id="toggle-preview" type="button" aria-expanded="false" aria-controls="code-preview">Aperçu Python</button></div><label for="editor">Texte / code</label><div class="editor-wrap"><pre id="line-numbers" aria-hidden="true"></pre><textarea id="editor" spellcheck="false" rows="12" maxlength="65536">def energie(m, v):
    return m * v**2 / 2

print(energie(5, 4))
</textarea></div><pre id="code-preview" hidden aria-label="Aperçu lexical Python"></pre><small>L’aperçu colore quelques mots-clés Python ; il ne valide ni la syntaxe ni l’exécution.</small><p id="editor-count" role="status"></p><button id="save-code" type="button">Télécharger le fichier</button>
<label for="open-code">Ouvrir un fichier texte (64 Kio maximum)</label><input type="file" id="open-code"><output id="editor-status" aria-live="polite"></output><small>Le contenu reste en mémoire jusqu’à fermeture de la page. Télécharge le fichier pour le conserver.</small></section>
<section id="board"><h2>Tableau blanc tactile</h2><p>Dessine avec le doigt, la souris ou le stylet. Les traits sont conservés uniquement dans cette page.</p>
<div class="board-tools"><label for="brush-color">Couleur</label><input id="brush-color" type="color" value="#172554">
<label for="brush-width">Épaisseur</label><select id="brush-width"><option value="2">Fine</option><option value="5" selected>Moyenne</option><option value="12">Large</option></select>
<label for="brush-mode">Outil</label><select id="brush-mode"><option value="pen">Crayon</option><option value="eraser">Gomme</option><option value="line">Droite</option><option value="rectangle">Rectangle</option><option value="ellipse">Ellipse</option></select></div>
<canvas id="drawing-board" width="1200" height="700" aria-label="Zone de dessin libre"></canvas>
<div class="board-actions"><button id="board-undo" type="button" disabled>Annuler le dernier trait</button><button id="board-redo" type="button" disabled>Rétablir</button><button id="board-clear" type="button">Effacer</button><button id="board-save" type="button">Exporter PNG</button></div>
<output id="board-status" aria-live="polite"></output><small>La taille du canevas est fixe (1200 × 700 px), adaptée visuellement à l’écran. Les figures ne sont pas des constructions géométriques certifiées.</small></section>
<section id="plot"><h2>Traceur de fonctions</h2><p>Sept familles prédéfinies, sans exécuter de code. Les courbes sont échantillonnées ; les angles trigonométriques sont en radians.</p>
<form id="plot-form"><label for="plot-family">Fonction</label><select id="plot-family"><option value="linear">ax + b</option><option value="quadratic" selected>ax² + bx + c</option><option value="cubic">ax³ + bx + c</option><option value="sin">a sin(bx) + c</option><option value="cos">a cos(bx) + c</option><option value="abs">a |x − b| + c</option><option value="reciprocal">a/(x − b) + c</option></select>
<div class="triple"><div><label for="plot-a">a</label><input id="plot-a" value="1" required maxlength="80"></div><div><label for="plot-b">b</label><input id="plot-b" value="0" required maxlength="80"></div><div><label for="plot-c">c</label><input id="plot-c" value="0" required maxlength="80"></div></div>
<div class="pair"><div><label for="plot-xmin">x minimum</label><input id="plot-xmin" value="-5" required maxlength="80"></div><div><label for="plot-xmax">x maximum</label><input id="plot-xmax" value="5" required maxlength="80"></div></div><button>Tracer</button></form>
<canvas class="math-canvas" id="plot-canvas" width="800" height="500" aria-label="Graphique de la fonction"></canvas><output id="plot-status" aria-live="polite"></output><button id="plot-export" disabled>Exporter PNG</button></section>
<section id="geometry"><h2>Géométrie — règle, rapporteur et compas numériques</h2><p>Mesures en unités du repère, non en centimètres d’écran. Les constructions sont calculées à partir des coordonnées.</p>
<form id="triangle-form"><h3>Triangle ABC</h3><div class="pair">
<div><label for="geo-ax">A · x</label><input id="geo-ax" value="0" required maxlength="80"></div><div><label for="geo-ay">A · y</label><input id="geo-ay" value="0" required maxlength="80"></div><div><label for="geo-bx">B · x</label><input id="geo-bx" value="3" required maxlength="80"></div><div><label for="geo-by">B · y</label><input id="geo-by" value="0" required maxlength="80"></div><div><label for="geo-cx">C · x</label><input id="geo-cx" value="0" required maxlength="80"></div><div><label for="geo-cy">C · y</label><input id="geo-cy" value="4" required maxlength="80"></div>
</div><button>Construire le triangle</button></form>
<form id="circle-form"><h3>Cercle</h3><div class="triple"><div><label for="geo-x">Centre x</label><input id="geo-x" value="0" required maxlength="80"></div><div><label for="geo-y">Centre y</label><input id="geo-y" value="0" required maxlength="80"></div><div><label for="geo-radius">Rayon</label><input id="geo-radius" value="2" required maxlength="80"></div></div><button>Construire le cercle</button></form>
<canvas class="math-canvas" id="geo-canvas" width="800" height="500" aria-label="Construction géométrique"></canvas><output id="geo-status" aria-live="polite"></output><button id="geo-export" disabled>Exporter PNG</button></section><section id="physics"><h2>Laboratoire de physique</h2><p>Modèles idéalisés en unités SI. Ces simulations ne remplacent pas une mesure expérimentale.</p>
<form id="motion-form"><h3>Mouvement rectiligne uniformément accéléré</h3><div class="pair"><div><label for="motion-mass">Masse (kg)</label><input id="motion-mass" value="2" required maxlength="80"></div><div><label for="motion-velocity">Vitesse initiale (m/s)</label><input id="motion-velocity" value="0" required maxlength="80"></div><div><label for="motion-acceleration">Accélération (m/s²)</label><input id="motion-acceleration" value="3" required maxlength="80"></div><div><label for="motion-duration">Durée (s)</label><input id="motion-duration" value="4" required maxlength="80"></div></div><button>Simuler le mouvement</button></form>
<canvas class="math-canvas" id="motion-canvas" width="800" height="500" aria-label="Position selon le temps"></canvas><output id="motion-status" aria-live="polite"></output><button id="motion-export" disabled>Exporter la courbe PNG</button>
<form id="resistor-form"><h3>Circuit continu — résistance idéale</h3><div class="triple"><div><label for="resistor-voltage">Tension (V)</label><input id="resistor-voltage" value="12" required maxlength="80"></div><div><label for="resistor-resistance">Résistance (Ω)</label><input id="resistor-resistance" value="6" required maxlength="80"></div><div><label for="resistor-duration">Durée (s)</label><input id="resistor-duration" value="10" required maxlength="80"></div></div><button>Calculer le circuit</button></form>
<output id="resistor-status" aria-live="polite"></output><small>Calculs d’un modèle ohmique idéal ; aucune commande de matériel électrique réel.</small></section>
<section id="technical"><h2>Atelier de dessin technique</h2><p>Construction paramétrique d’un bloc rectangulaire, vues de face, dessus et droite. Dimensions réelles saisies en millimètres, vues séparées à une échelle visuelle commune.</p>
<form id="block-form"><div class="triple"><div><label for="block-length">Longueur (mm)</label><input id="block-length" value="80" required maxlength="80"></div><div><label for="block-width">Profondeur (mm)</label><input id="block-width" value="50" required maxlength="80"></div><div><label for="block-height">Hauteur (mm)</label><input id="block-height" value="30" required maxlength="80"></div></div><button>Générer les trois vues cotées</button></form>
<canvas class="math-canvas" id="block-canvas" width="1000" height="760" aria-label="Trois vues orthogonales cotées du bloc"></canvas>
<output id="block-status" aria-live="polite"></output><button id="block-export" disabled>Exporter le plan PNG</button>
<small>Schéma pédagogique, non normalisé pour fabrication. Échelle d’impression, tolérances, coupes, hachures, assemblages et formats CAO restent à développer.</small></section><section id="studio3d"><h2>Espace 3D · représentation et animation</h2><p>Visualisation locale de solides paramétriques en projection orthographique. Modèles pédagogiques, non certifiés pour fabrication.</p>
<form id="solid-form"><label for="solid-shape">Solide</label><select id="solid-shape"><option value="box">Bloc rectangulaire</option><option value="cylinder">Cylindre</option><option value="sphere">Sphère</option></select><div class="triple"><div><label id="solid-label1" for="solid-d1">Longueur (mm)</label><input id="solid-d1" value="80" maxlength="80" required></div><div id="solid-field2"><label id="solid-label2" for="solid-d2">Profondeur (mm)</label><input id="solid-d2" value="50" maxlength="80" required></div><div id="solid-field3"><label for="solid-d3">Hauteur (mm)</label><input id="solid-d3" value="30" maxlength="80" required></div></div><button>Créer le solide</button></form>
<div class="triple"><div><label for="scene-yaw">Rotation horizontale (°)</label><input id="scene-yaw" type="range" min="-180" max="180" value="45" step="0.1"></div><div><label for="scene-pitch">Inclinaison (°)</label><input id="scene-pitch" type="range" min="-90" max="90" value="35.264" step="0.001"></div><div><label for="scene-zoom">Zoom</label><input id="scene-zoom" type="range" min="0.5" max="2" step="0.05" value="1"></div></div>
<div class="board-actions"><button id="scene-iso" type="button">Isométrique</button><button id="scene-front" type="button">Face</button><button id="scene-top" type="button">Dessus</button><button id="scene-side" type="button">Côté</button><button id="scene-wire" type="button" aria-pressed="false">Filaire</button></div>
<canvas class="math-canvas" id="scene-canvas" width="960" height="580" aria-label="Solide en trois dimensions"></canvas>
<output id="scene-status" aria-live="polite"></output><label for="scene-speed">Vitesse de rotation (°/s)</label><select id="scene-speed"><option value="15">15</option><option value="45" selected>45</option><option value="90">90</option></select>
<div class="board-actions"><button id="scene-play" disabled type="button" aria-pressed="false">Animer</button><button id="scene-png" disabled type="button">Image PNG</button><button id="scene-obj" disabled type="button">Maillage OBJ</button></div>
<small>Animation de rotation uniquement ; pas de dynamique physique, assemblages, collisions ou export vidéo. Les surfaces courbes sont polygonisées. OBJ sans unités natives : les coordonnées exportées représentent des millimètres.</small></section>
<section id="trajectory"><h2>Physique · trajectoire balistique</h2><p>Modèle idéal sans frottement, gravité constante, départ et arrivée à même hauteur.</p><form id="trajectory-form"><div class="triple"><div><label for="trajectory-speed">Vitesse (m/s)</label><input id="trajectory-speed" value="20" maxlength="80" required></div><div><label for="trajectory-angle">Angle (°)</label><input id="trajectory-angle" value="45" maxlength="80" required></div><div><label for="trajectory-gravity">Gravité (m/s²)</label><input id="trajectory-gravity" value="9.81" maxlength="80" required></div></div><button>Calculer la trajectoire</button></form><canvas class="math-canvas" id="trajectory-canvas" width="800" height="500" aria-label="Trajectoire du projectile"></canvas><output id="trajectory-status" aria-live="polite"></output><button id="trajectory-export" disabled>Exporter PNG</button></section><section id="assembly3d"><h2>Scènes 3D · assemblages et animation</h2><p>Jusqu’à huit pièces. Les positions initiales, déplacements finaux et rotations autour de Y définissent deux images clés par pièce. Coordonnées en millimètres.</p>
<div class="board-actions"><button id="assembly-demo" type="button">Exemple : assemblage éclaté</button><button id="assembly-clear" type="button">Nouvelle scène vide</button></div>
<form id="assembly-form"><label for="assembly-select">Pièce à créer ou modifier</label><select id="assembly-select"><option value="new">Nouvelle pièce</option></select>
<label for="assembly-shape">Forme</label><select id="assembly-shape"><option value="box">Bloc</option><option value="cylinder">Cylindre</option><option value="sphere">Sphère</option></select>
<label for="assembly-dimensions">Dimensions (séparer par ;)</label><input id="assembly-dimensions" value="80;50;12" maxlength="244" required><small>Bloc : longueur ; profondeur ; hauteur. Cylindre : diamètre ; hauteur. Sphère : diamètre.</small>
<div class="pair"><div><label for="assembly-position">Position X ; Y ; Z</label><input id="assembly-position" value="0;0;0" maxlength="244" required></div><div><label for="assembly-displacement">Déplacement X ; Y ; Z</label><input id="assembly-displacement" value="0;40;0" maxlength="244" required></div></div>
<label for="assembly-rotation">Rotation finale autour de Y (°)</label><input id="assembly-rotation" value="0" maxlength="80" required>
<div class="board-actions"><button id="assembly-apply">Enregistrer la pièce</button><button id="assembly-remove" type="button" disabled>Supprimer la pièce</button></div></form>
<output id="assembly-status" aria-live="polite"></output>
<div class="triple"><div><label for="assembly-yaw">Vue horizontale</label><input id="assembly-yaw" type="range" min="-180" max="180" value="45"></div><div><label for="assembly-pitch">Inclinaison</label><input id="assembly-pitch" type="range" min="-90" max="90" value="35" step="1"></div><div><label for="assembly-duration">Durée (s)</label><select id="assembly-duration"><option value="2">2</option><option value="4" selected>4</option><option value="8">8</option></select></div></div>
<canvas class="math-canvas" id="assembly-canvas" width="960" height="580" aria-label="Vue 3D de l’assemblage"></canvas>
<label for="assembly-time">Chronologie (0 à 100 %)</label><input type="range" id="assembly-time" min="0" max="100" value="0" step="0.1"><output id="assembly-time-label">0 %</output>
<div class="board-actions"><button id="assembly-play" type="button" disabled aria-pressed="false">Lire</button><button id="assembly-reset" type="button" disabled>Retour au début</button><button id="assembly-png" type="button" disabled>Image PNG</button><button id="assembly-obj" type="button" disabled>OBJ de la pose</button><button id="assembly-json" type="button" disabled>Scène JSON</button></div>
<small>Animation linéaire descriptive ; ni collisions, ni contraintes mécaniques, ni validation de fabrication. Rendu par tri des faces, pouvant présenter des occultations imparfaites pour des objets qui se croisent.</small></section><section id="precision"><h2>Dessin industriel · coupe de tube</h2><p>Coupe axiale hachurée et vue en bout à échelle visuelle commune. Tube droit ouvert, sans filetage ni tolérances de fabrication.</p>
<form id="tube-form"><div class="triple"><div><label for="tube-outer">Diamètre extérieur (mm)</label><input id="tube-outer" value="60" maxlength="80" required></div><div><label for="tube-inner">Diamètre intérieur (mm)</label><input id="tube-inner" value="40" maxlength="80" required></div><div><label for="tube-length">Longueur (mm)</label><input id="tube-length" value="100" maxlength="80" required></div></div><button>Tracer la coupe</button></form>
<svg id="tube-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 580" role="img" aria-label="Coupe axiale et vue en bout du tube"></svg><output id="tube-status" aria-live="polite"></output><button id="tube-export" disabled>Exporter le plan SVG</button>
<small>Les dimensions numériques sont exactes. Les traits, hachures et cotes constituent une représentation pédagogique, sans conformité ISO ni échelle d’impression certifiée.</small></section>
<section id="optics"><h2>Laboratoire d’optique · interface plane</h2><p>Lois de la réflexion et de Snell-Descartes. Angles mesurés par rapport à la normale.</p>
<form id="optics-form"><div class="triple"><div><label for="optics-n1">Indice du milieu 1</label><input id="optics-n1" value="1" maxlength="80" required></div><div><label for="optics-n2">Indice du milieu 2</label><input id="optics-n2" value="1.5" maxlength="80" required></div><div><label for="optics-incidence">Incidence (°)</label><input id="optics-incidence" value="30" maxlength="80" required></div></div><button>Tracer les rayons</button></form>
<canvas class="math-canvas" id="optics-canvas" width="800" height="500" aria-label="Rayons incident, réfléchi et réfracté"></canvas><output id="optics-status" aria-live="polite"></output><button id="optics-export" disabled>Exporter PNG</button><small>Rayons idéalisés ; pas de calcul d’intensité, polarisation ou dispersion.</small></section><section id="chemistry"><h2>CHEMISTRY LAB · Tableau périodique</h2><p>118 symboles et numéros atomiques. Les masses molaires de référence sont arrondies et disponibles pour une sélection d’éléments ; aucune masse inventée pour les autres.</p><div id="periodic-grid" aria-label="Tableau périodique"></div><output id="element-status" aria-live="polite"></output>
<h3>Calculs molaires et concentration</h3><form id="molar-form"><label for="molar-formula">Formule neutre (ex. Ca(OH)2)</label><input id="molar-formula" value="H2O" maxlength="80" required><div class="pair"><div><label for="molar-mass">Masse (g)</label><input id="molar-mass" value="18.015" maxlength="80" required></div><div><label for="molar-volume">Volume de solution (L)</label><input id="molar-volume" value="1" maxlength="80" required></div></div><button>Calculer</button></form><output id="molar-status" aria-live="polite"></output>
<h3>Équilibrage par conservation des atomes</h3><form id="balance-form"><label for="balance-left">Réactifs séparés par +</label><input id="balance-left" value="H2 + O2" maxlength="640" required><label for="balance-right">Produits séparés par +</label><input id="balance-right" value="H2O" maxlength="640" required><button>Équilibrer</button></form><output id="balance-status" aria-live="polite"></output><small>Équilibrage formel des espèces neutres fournies ; ne prédit ni la faisabilité ni les conditions d’une réaction. Aucun protocole expérimental.</small>
<h3>Molécules en 3D</h3><form id="molecule-form"><label for="molecule-name">Modèle</label><select id="molecule-name"><option>H2O</option><option>CO2</option><option>CH4</option><option>NH3</option><option>O2</option></select><button>Afficher</button></form><canvas class="math-canvas" id="molecule-canvas" width="800" height="440" aria-label="Modèle moléculaire 3D"></canvas><output id="molecule-status" aria-live="polite"></output><label for="molecule-angle">Rotation</label><input type="range" id="molecule-angle" min="-180" max="180" step="1" value="25"><div class="board-actions"><button id="molecule-play" disabled type="button" aria-pressed="false">Animer</button><button id="molecule-png" disabled type="button">Exporter PNG</button></div><small>Géométries schématiques, pas de distances mesurées, d’orbitales ni de dynamique moléculaire.</small></section><section id="biology"><h2>BIOLOGY LAB · Cellules et génétique</h2><p>Schémas biologiques simplifiés pour apprendre. Aucun diagnostic, modèle clinique ou observation microscopique réelle.</p>
<h3>Anatomie cellulaire</h3><form id="cell-form"><label for="cell-kind">Type de cellule</label><select id="cell-kind"><option value="animal">Animale</option><option value="plant">Végétale photosynthétique</option></select><button>Observer</button></form>
<label for="cell-zoom">Grossissement du schéma (non calibré)</label><input type="range" id="cell-zoom" min="1" max="2" step="0.1" value="1">
<canvas class="math-canvas" id="cell-canvas" width="800" height="440" aria-label="Schéma de cellule"></canvas><label for="cell-organelle">Structure à étudier</label><select id="cell-organelle" disabled></select><output id="cell-status" aria-live="polite"></output><button id="cell-png" type="button" disabled>Exporter PNG</button>
<h3>Hérédité mendélienne · un locus</h3><form id="cross-form"><div class="pair"><div><label for="cross-p1">Parent 1</label><select id="cross-p1"><option>AA</option><option selected>Aa</option><option>aa</option></select></div><div><label for="cross-p2">Parent 2</label><select id="cross-p2"><option>AA</option><option selected>Aa</option><option>aa</option></select></div></div><button>Construire l’échiquier de Punnett</button></form><div id="cross-grid"></div><output id="cross-status" aria-live="polite"></output><small>Modèle à deux allèles avec dominance complète et ségrégation équiprobable. Ne décrit pas les traits humains complexes.</small>
<h3>Mitose · animation par étapes</h3><canvas class="math-canvas" id="mitosis-canvas" width="800" height="380" aria-label="Étapes schématiques de division cellulaire"></canvas><label for="mitosis-step">Étape</label><input type="range" id="mitosis-step" min="0" max="5" step="1" value="0" disabled><output id="mitosis-status" aria-live="polite"></output><div class="board-actions"><button id="mitosis-play" type="button" disabled aria-pressed="false">Lire</button><button id="mitosis-png" type="button" disabled>Exporter PNG</button></div>
<h3>ADN · double hélice schématique</h3><canvas class="math-canvas" id="dna-canvas" width="800" height="440" aria-label="Double hélice de l’ADN"></canvas><label for="dna-angle">Rotation de la représentation 3D</label><input type="range" id="dna-angle" min="-180" max="180" value="30" disabled><output id="dna-status" aria-live="polite"></output><button id="dna-png" type="button" disabled>Exporter PNG</button><small>Exemple fictif de paires complémentaires ; ni structure atomique mesurée ni fonction génétique attribuée.</small></section><section id="scientific-data"><h2>SCIENTIFIC DATA STUDIO · Tableur et statistiques</h2><p>Tableur numérique à deux colonnes, jusqu’à 200 lignes. X et Y : décimaux ou fractions. Y accepte aussi =X+2, =X-2, =X*2 ou =X/2 ; pas de code arbitraire.</p>
<form id="data-form"><div class="board-actions"><button id="data-add" type="button">Ajouter une ligne</button><button id="data-remove" type="button">Retirer la dernière</button><button id="data-example" type="button">Exemple linéaire</button></div>
<div class="data-table-scroll"><table><thead><tr><th>Ligne</th><th>X</th><th>Y</th></tr></thead><tbody id="data-rows"></tbody></table></div><button>Analyser les données</button></form>
<label for="data-import">Importer CSV UTF-8 (en-tête X,Y ; 64 Kio maximum)</label><input id="data-import" type="file" accept=".csv,text/csv">
<output id="data-status" aria-live="polite"></output><div class="board-actions"><button id="data-csv" disabled type="button">CSV numérique</button><button id="data-report" disabled type="button">Rapport JSON</button><button id="data-png" disabled type="button">Graphique PNG</button></div>
<label for="data-chart">Graphique</label><select id="data-chart"><option value="scatter">Nuage de points et régression</option><option value="line">Courbe dans l’ordre des lignes</option><option value="histogram">Histogramme de Y</option></select>
<canvas class="math-canvas" id="data-canvas" width="900" height="520" aria-label="Graphique des données scientifiques"></canvas>
<small>Variance et écart-type d’échantillon (n−1). Incertitude-type A de la moyenne sous hypothèse de répétitions indépendantes ; pas d’incertitude instrumentale ni d’intervalle de confiance. Une corrélation ne démontre pas la causalité.</small>
<h3>Probabilités · distribution binomiale</h3><form id="binomial-form"><div class="pair"><div><label for="binomial-n">Nombre d’essais (1–100)</label><input id="binomial-n" type="number" min="1" max="100" step="1" value="10" required></div><div><label for="binomial-p">Probabilité de succès</label><input id="binomial-p" value="1/2" maxlength="80" required></div></div><button>Calculer la distribution</button></form><canvas class="math-canvas" id="binomial-canvas" width="900" height="420" aria-label="Distribution binomiale"></canvas><output id="binomial-status" aria-live="polite"></output><button id="binomial-png" disabled type="button">Exporter PNG</button><small>Essais de Bernoulli indépendants et probabilité constante. Résultats affichés numériquement.</small></section><section id="document-studio"><h2>SCIENTIFIC DOCUMENT STUDIO · Rapport de recherche</h2><p>Rédaction structurée, aperçu et export local. Le texte reste littéral ; le balisage HTML fourni par l’utilisateur n’est jamais exécuté.</p>
<form id="report-form"><label for="report-title">Titre</label><input id="report-title" maxlength="200" required value="Rapport scientifique"><label for="report-author">Auteur(s)</label><input id="report-author" maxlength="200">
<label for="report-abstract">Résumé</label><textarea id="report-abstract" maxlength="8000" rows="3"></textarea><label for="report-method">Méthode</label><textarea id="report-method" maxlength="8000" rows="3"></textarea><label for="report-results">Résultats</label><textarea id="report-results" maxlength="8000" rows="3"></textarea><label for="report-discussion">Discussion</label><textarea id="report-discussion" maxlength="8000" rows="3"></textarea><label for="report-conclusion">Conclusion</label><textarea id="report-conclusion" maxlength="8000" rows="3"></textarea>
<h3>Équations · source LaTeX</h3><div id="report-equations"></div><button id="report-equation-add" type="button">Ajouter une équation</button><small>Source conservée telle quelle, sans compilation ni vérification mathématique.</small>
<h3>Bibliographie manuelle</h3><div id="report-references"></div><button id="report-ref-add" type="button">Ajouter une référence</button><small>Les DOI sont contrôlés syntaxiquement, pas recherchés ni vérifiés.</small>
<button>Générer l’aperçu</button></form>
<label for="report-import">Reprendre un brouillon JSON exporté (180 Kio maximum)</label><input id="report-import" type="file" accept=".json,application/json">
<output id="report-status" aria-live="polite"></output><div class="board-actions"><button id="report-md" type="button" disabled>Markdown</button><button id="report-html" type="button" disabled>HTML imprimable</button><button id="report-json" type="button" disabled>Brouillon JSON</button></div>
<article id="report-preview" aria-label="Aperçu du rapport"></article><small>Pour imprimer ou enregistrer en PDF, ouvrir le HTML exporté dans un navigateur et utiliser sa fonction d’impression. Pas de moteur PDF, DOCX ou LaTeX intégré.</small></section><section id="research-studio"><h2>RESEARCH INTELLIGENCE STUDIO · Journal scientifique</h2><p>Organiser une hypothèse testable, ses sources et ses observations. Les déclarations ne constituent pas des preuves vérifiées.</p>
<form id="research-form"><label for="research-hypothesis">Hypothèse</label><textarea id="research-hypothesis" maxlength="1000" rows="3" required></textarea><label for="research-prediction">Prédiction testable et critère de réfutation</label><textarea id="research-prediction" maxlength="2000" rows="3" required></textarea>
<h3>Sources</h3><div id="research-sources"></div><button id="research-sources-add" type="button">Ajouter une source</button><small>Identifiants alphanumériques uniques, par exemple S1. Les liens et références restent du texte, aucune requête externe.</small>
<h3>Observations et contre-preuves</h3><div id="research-evidence"></div><button id="research-evidence-add" type="button">Ajouter une observation</button>
<h3>Journal expérimental</h3><div id="research-experiments"></div><button id="research-experiments-add" type="button">Ajouter une expérience</button>
<button>Examiner le dossier</button></form>
<label for="research-import">Importer un dossier JSON (512 Kio maximum)</label><input id="research-import" type="file" accept=".json,application/json">
<output id="research-status" aria-live="polite"></output><div class="board-actions"><button id="research-export" type="button" disabled>Exporter le dossier JSON</button><button id="research-draft" type="button" disabled>Exporter le brouillon JSON</button></div>
<small>Le SHA-256 identifie le contenu normalisé, pas son authenticité. Aucune promotion dans la mémoire d’apprentissage ni modification neuronale automatique.</small></section><section id="bibliography"><h2>PROMETHEUS · Recherche bibliographique</h2><p>Recherche de métadonnées Crossref : titres, DOI, années et types de publications. Aucun texte intégral, validation scientifique ou contrôle des rétractations.</p><output id="bib-network" aria-live="polite">Vérification de l’autorisation réseau…</output><form id="bib-form"><label for="bib-query">Sujet public uniquement (pas de données personnelles)</label><input id="bib-query" maxlength="300" required><label for="bib-rows">Nombre maximal de résultats</label><input id="bib-rows" type="number" min="1" max="20" value="10" required><label><input id="bib-consent" type="checkbox" required> J’autorise l’envoi de ce sujet public à Crossref pour cette recherche.</label><button id="bib-search" disabled>Rechercher</button></form><output id="bib-status" aria-live="polite"></output><div id="bib-results"></div><button id="bib-export" disabled type="button">Exporter les métadonnées JSON</button><small>Ajout manuel au journal : une référence bibliographique ne constitue pas une preuve. Aucune intégration automatique au corpus d’apprentissage.</small></section></div></main><script src="/workspace.js" defer></script></body></html>"""
CSS="""
:root{font:16px system-ui,sans-serif;color-scheme:light dark;line-height:1.5}*{box-sizing:border-box}body{background:Canvas;color:CanvasText;margin:0}main{max-width:1280px;margin:auto;padding:clamp(14px,3vw,36px)}header{border-bottom:1px solid GrayText;padding-bottom:18px}h1{font-size:clamp(1.8rem,4vw,2.8rem);margin:.2em 0}h2{font-size:1.25rem;margin:0}.eyebrow{font-size:.75rem;letter-spacing:.12em;color:GrayText}a{color:LinkText}nav{display:flex;flex-wrap:wrap;gap:16px;padding:16px 0}.workspace{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}section{border:1px solid GrayText;border-radius:12px;padding:16px;min-width:0}#code{grid-column:1/-1}label{display:block;font-weight:600;margin:10px 0 4px}input,select,textarea,button{font:inherit;color:inherit;background:Canvas;border:1px solid GrayText;border-radius:8px;padding:10px;max-width:100%;min-height:44px}input,textarea,select{width:100%;min-width:0}button{margin-top:10px;cursor:pointer;background:#17654c;color:white}button:disabled{opacity:.5}textarea{font:15px/1.6 monospace;resize:vertical;tab-size:4;white-space:pre;overflow:auto}output{display:block;white-space:pre-wrap;overflow-wrap:anywhere;margin:12px 0}small{display:block;color:GrayText}.pair{display:grid;grid-template-columns:1fr 1fr;gap:8px}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:7px;border-bottom:1px solid GrayText;text-align:left}summary{cursor:pointer}*:focus-visible{outline:3px solid #3289cc;outline-offset:2px}@media(max-width:700px){.workspace{grid-template-columns:minmax(0,1fr)}}
#board{grid-column:1/-1}.editor-tools,.board-actions{display:flex;gap:8px;flex-wrap:wrap}.editor-wrap{display:grid;grid-template-columns:3.6rem minmax(0,1fr);border:1px solid GrayText;border-radius:8px;overflow:hidden}.editor-wrap textarea{margin:0;border:0;border-radius:0;min-height:14rem;line-height:24px;padding:10px;resize:vertical}.editor-wrap pre{font:15px/24px monospace;padding:10px 8px;margin:0;overflow:hidden;text-align:right;color:GrayText;border-right:1px solid GrayText;min-height:0;height:0;min-height:100%;user-select:none;white-space:pre}#code-preview{font:15px/1.6 monospace;overflow:auto;max-height:24rem;border:1px solid GrayText;padding:12px;border-radius:8px;white-space:pre}.py-keyword{color:light-dark(#7c3aed,#c4b5fd);font-weight:600}[hidden]{display:none!important}.board-tools{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;align-items:center}.board-tools label{margin:0}.board-tools input,.board-tools select{grid-row:2}.board-tools input[type=color]{padding:4px}#drawing-board{display:block;width:100%;height:auto;aspect-ratio:12/7;background:#fff;border:1px solid GrayText;border-radius:8px;margin-top:12px;touch-action:none}.board-actions button{flex:1 1 9rem}@media(max-width:440px){.board-tools{display:block}.board-tools label{margin-top:8px}.editor-wrap{grid-template-columns:2.7rem minmax(0,1fr)}}

.math-canvas{display:block;width:100%;height:auto;background:#fff;border:1px solid GrayText;border-radius:8px;margin-top:12px}.triple{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}#geometry h3{font-size:1rem;margin:16px 0 0}@media(max-width:440px){.triple{grid-template-columns:minmax(0,1fr)}}
#physics h3,#technical h3{font-size:1rem;margin:16px 0 0}#technical{grid-column:1/-1}
#studio3d{grid-column:1/-1}#scene-canvas{touch-action:none;cursor:grab}#scene-canvas:active{cursor:grabbing}#studio3d input[type=range]{padding:0}#scene-wire[aria-pressed=true],#scene-play[aria-pressed=true]{background:#1d4ed8}
#assembly3d{grid-column:1/-1}#assembly3d input[type=range]{padding:0}#assembly-play[aria-pressed=true]{background:#1d4ed8}
#precision{grid-column:1/-1}#tube-svg{display:block;width:100%;height:auto;background:#fff;border:1px solid #94a3b8;border-radius:8px}
#chemistry{grid-column:1/-1}#periodic-grid{display:grid;grid-template-columns:repeat(18,minmax(0,1fr));gap:2px;margin:12px 0}#periodic-grid button{font-size:clamp(8px,1.4vw,14px);min-width:0;padding:4px 0;line-height:1.2;white-space:nowrap}#periodic-grid button[aria-pressed=true]{outline:2px solid #38bdf8;outline-offset:-2px}#chemistry input[type=range]{padding:0}
#biology{grid-column:1/-1}#biology input[type=range]{padding:0}#cross-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;margin:12px 0;max-width:360px}#cross-grid span{padding:10px;text-align:center;background:#e2e8f0;color:#0f172a;border-radius:5px}#cross-grid span[data-offspring=true]{background:#bfdbfe}
#scientific-data{grid-column:1/-1}.data-table-scroll{max-height:380px;overflow:auto}#data-rows input{min-width:0;width:100%;box-sizing:border-box}#data-rows td{vertical-align:middle}#data-rows td:first-child{width:3em}#data-rows td:nth-child(n+2){width:45%}
#document-studio{grid-column:1/-1}#report-preview{background:#fff;color:#172033;padding:20px;border-radius:8px;overflow-wrap:anywhere}#report-preview:empty{display:none}#report-preview p,#report-preview pre{white-space:pre-wrap;overflow-wrap:anywhere}#report-preview pre{background:#edf2f7;padding:12px}#report-preview h2{border-bottom:1px solid #cbd5e1}#report-references>div,#report-equations>div{border:1px solid #94a3b8;border-radius:8px;padding:10px;margin:8px 0}#report-form textarea{box-sizing:border-box;width:100%}
#research-studio{grid-column:1/-1}#research-studio textarea{width:100%;box-sizing:border-box}#research-studio fieldset{min-width:0;border:1px solid #94a3b8;border-radius:8px;margin:10px 0;padding:12px}#research-status{overflow-wrap:anywhere}
#bibliography{grid-column:1/-1}#bib-results article{border:1px solid #94a3b8;border-radius:8px;padding:12px;margin:8px 0;overflow-wrap:anywhere}#bib-consent{width:auto;display:inline-block}#bib-status{overflow-wrap:anywhere}
#infinity-control{grid-column:1/-1}#infinity-control input[type=checkbox]{width:auto;min-height:0;vertical-align:middle}#resource-status,#backup-status{overflow-wrap:anywhere}
#infinity-compute{grid-column:1/-1}#compute-status{max-height:24rem;overflow:auto;overflow-wrap:anywhere}
"""
JS="""
'use strict';
const $=id=>document.getElementById(id);
/* Animation render limits, not hardware power measurements. */
const energyPreference=window.matchMedia('(prefers-reduced-motion: reduce)');
const energyRates={eco:15,balanced:30,performance:60};
function effectiveEnergyMode(){const mode=$('energy-mode').value;return mode==='auto'?(energyPreference.matches?'eco':'balanced'):mode;}
function frameDue(t,last){return last===null||t-last>=1000/energyRates[effectiveEnergyMode()]-.5;}
function stopOtherAnimations(keep){if(effectiveEnergyMode()!=='eco')return;for(const [name,stop] of [['scene',stopScene],['assembly',stopAssembly],['molecule',stopMolecule],['mitosis',stopMitosis]])if(name!==keep)stop();}
function updateEnergy(){const mode=effectiveEnergyMode();$('energy-status').textContent='Profil '+({eco:'économie',balanced:'équilibré',performance:'performance'}[mode])+' · cible maximale '+energyRates[mode]+' images/s. '+(mode==='eco'?'Une seule animation à la fois.':'');if(mode==='eco')stopOtherAnimations(null);}

async function request(path,body){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
 if(!r.ok)throw new Error('Valeur ou opération invalide.');return r.json();
}
function option(v){const n=document.createElement('option');n.value=v;n.textContent=v;return n;}
let groups=[];
function fillUnits(){
 const g=groups[Number($('family').value)];if(!g)return;
 for(const id of ['source','target'])$(id).replaceChildren(...g.units.map(u=>option(u.unit)));
 $('target').selectedIndex=Math.max(0,g.units.length-1);
 const rows=g.units.map(u=>{const tr=document.createElement('tr');for(const v of [u.unit,u.scale,u.offset]){const td=document.createElement('td');td.textContent=v;tr.append(td);}return tr;});
 $('unit-table').replaceChildren(...rows);$('convert-result').textContent='';
}
$('family').addEventListener('change',fillUnits);
(async()=>{try{const r=await fetch('/workspace/units',{cache:'no-store'});if(!r.ok)throw Error();groups=await r.json();
 $('family').replaceChildren(...groups.map((g,i)=>{const n=option(g.family);n.value=String(i);return n;}));fillUnits();$('convert-button').disabled=false;
}catch{$('convert-result').textContent='Référence de mesure indisponible.';}})();
$('calc-form').addEventListener('submit',async e=>{e.preventDefault();const out=$('calc-result');try{const r=await request('/workspace/calculate',{left:$('left').value,operation:$('operation').value,right:$('right').value});out.textContent='Résultat exact : '+r.value;}catch{out.textContent='Calcul impossible : vérifier les nombres et l’opération.';}});
$('convert-form').addEventListener('submit',async e=>{e.preventDefault();const out=$('convert-result');try{const r=await request('/workspace/convert',{value:$('measure-value').value,source:$('source').value,target:$('target').value});out.textContent=r.value+' '+r.unit+' (exact)';}catch{out.textContent='Conversion impossible : vérifier la valeur et les unités.';}});
function count(){const v=$('editor').value;$('editor-count').textContent=v.split('\\n').length+' lignes · '+v.length+' caractères';}
$('editor').addEventListener('input',count);count();
$('save-code').addEventListener('click',()=>{
 const name=$('filename').value.trim();if(!/^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,99}$/.test(name)||name.includes('..')){$('editor-status').textContent='Nom de fichier invalide.';return;}
 const url=URL.createObjectURL(new Blob([$('editor').value],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);$('editor-status').textContent='Téléchargement demandé.';
});
$('open-code').addEventListener('change',async e=>{const file=e.target.files[0];if(!file)return;
 if(file.size>65536){$('editor-status').textContent='Fichier trop volumineux.';e.target.value='';return;}
 try{const s=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());if(s.includes(String.fromCharCode(0)))throw Error();
 $('editor').value=s;$('filename').value=file.name.slice(0,100);$('editor').dispatchEvent(new Event('input',{bubbles:true}));$('editor-status').textContent='Fichier ouvert.';}catch{$('editor-status').textContent='Fichier texte UTF-8 requis.';}finally{e.target.value='';}
});

/* Local editor tools: plain text only, no HTML injection or evaluation. */
const editor=$('editor'),gutter=$('line-numbers'),preview=$('code-preview');
const keywords=new Set('False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield'.split(' '));
function updateEditor(){
 const lines=editor.value.split('\\n');
 gutter.textContent=lines.map((_,i)=>i+1).join('\\n');
 gutter.scrollTop=editor.scrollTop;
 if(!preview.hidden){
  const fragment=document.createDocumentFragment();
  for(const part of editor.value.split(/(\\b[A-Za-z_][A-Za-z_0-9]*\\b)/)){
   if(keywords.has(part)){const span=document.createElement('span');span.className='py-keyword';span.textContent=part;fragment.append(span);}
   else fragment.append(document.createTextNode(part));
  }
  preview.replaceChildren(fragment);
 }
}
function indent(remove){
 const value=editor.value,start=editor.selectionStart,end=editor.selectionEnd;
 const first=value.lastIndexOf('\\n',start-1)+1;
 const selected=value.slice(first,end);
 const changed=selected.split('\\n').map(line=>remove?line.replace(/^( {1,4}|\\t)/,''):'    '+line).join('\\n');
 if(value.length-selected.length+changed.length>65536){$('editor-status').textContent='Limite de taille atteinte.';return;}
 editor.setRangeText(changed,first,end,'select');
 editor.dispatchEvent(new Event('input',{bubbles:true}));editor.focus();
}
$('indent-code').addEventListener('click',()=>indent(false));
$('dedent-code').addEventListener('click',()=>indent(true));
$('toggle-preview').addEventListener('click',()=>{preview.hidden=!preview.hidden;$('toggle-preview').setAttribute('aria-expanded',String(!preview.hidden));updateEditor();});
editor.addEventListener('input',updateEditor);
editor.addEventListener('scroll',()=>{gutter.scrollTop=editor.scrollTop;});
$('open-code').addEventListener('change',()=>{ /* import finishes asynchronously; original importer dispatches input below */ });
updateEditor();

/* Fixed-resolution local drawing. Bounded history and points, no uploads. */
const canvas=$('drawing-board'),ctx=canvas.getContext('2d');
const strokes=[],redo=[];let active=null,pointer=null;
const MAX_STROKES=160,MAX_POINTS=1000;
function point(e){const r=canvas.getBoundingClientRect();return [Math.max(0,Math.min(canvas.width,(e.clientX-r.left)*canvas.width/r.width)),Math.max(0,Math.min(canvas.height,(e.clientY-r.top)*canvas.height/r.height))];}
function paint(s){
 const points=s.points,a=points[0],b=points[points.length-1];
 ctx.strokeStyle=s.mode==='eraser'?'#ffffff':s.color;ctx.fillStyle=ctx.strokeStyle;
 ctx.lineWidth=s.width;ctx.lineJoin='round';ctx.lineCap='round';ctx.beginPath();
 if(s.mode==='rectangle'){ctx.rect(Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.abs(b[0]-a[0]),Math.abs(b[1]-a[1]));}
 else if(s.mode==='ellipse'){ctx.ellipse((a[0]+b[0])/2,(a[1]+b[1])/2,Math.max(.1,Math.abs(b[0]-a[0])/2),Math.max(.1,Math.abs(b[1]-a[1])/2),0,0,2*Math.PI);}
 else if(s.mode==='line'){ctx.moveTo(...a);ctx.lineTo(...b);}
 else if(points.length===1){ctx.arc(a[0],a[1],s.width/2,0,2*Math.PI);ctx.fill();return;}
 else{ctx.moveTo(...a);for(const p of points.slice(1))ctx.lineTo(...p);}
 ctx.stroke();
}
function redraw(){ctx.fillStyle='#ffffff';ctx.fillRect(0,0,canvas.width,canvas.height);for(const s of strokes)paint(s);if(active)paint(active);}
function status(message){$('board-status').textContent=message||strokes.length+' trait(s)';$('board-undo').disabled=!!active||!strokes.length;$('board-redo').disabled=!!active||!redo.length;}
function abort(){active=null;pointer=null;redraw();status();}
canvas.addEventListener('pointerdown',e=>{
 if(pointer!==null||e.button!==0)return;
 if(strokes.length>=MAX_STROKES){status('Limite de 160 traits. Exporte ou efface le tableau.');return;}
 e.preventDefault();pointer=e.pointerId;canvas.setPointerCapture(pointer);
 active={mode:$('brush-mode').value,color:$('brush-color').value,width:Number($('brush-width').value),points:[point(e)]};redraw();status();
});
canvas.addEventListener('pointermove',e=>{if(!active||pointer!==e.pointerId)return;
 const p=point(e);if(['line','rectangle','ellipse'].includes(active.mode)){active.points[1]=p;}
 else if(active.points.length<MAX_POINTS){active.points.push(p);}else{return;}redraw();});
canvas.addEventListener('pointerup',e=>{if(!active||pointer!==e.pointerId)return;
 if(active.points.length<MAX_POINTS)active.points.push(point(e));
 strokes.push(active);redo.length=0;active=null;pointer=null;redraw();status();});
canvas.addEventListener('pointercancel',e=>{if(pointer===e.pointerId)abort();});
canvas.addEventListener('lostpointercapture',e=>{if(pointer===e.pointerId)abort();});
$('board-undo').addEventListener('click',()=>{if(!active&&strokes.length){redo.push(strokes.pop());redraw();status();}});
$('board-redo').addEventListener('click',()=>{if(!active&&redo.length&&strokes.length<MAX_STROKES){strokes.push(redo.pop());redraw();status();}});
$('board-clear').addEventListener('click',()=>{if(active)return;if(strokes.length&&!window.confirm('Effacer définitivement les traits du tableau ?'))return;strokes.length=redo.length=0;redraw();status();});
$('board-save').addEventListener('click',()=>{if(active)return;canvas.toBlob(blob=>{if(!blob){status('Export impossible.');return;}const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='tableau-professeur.png';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);status('Téléchargement PNG demandé.');},'image/png');});
redraw();status();

/* Numeric plotting and coordinate geometry. No dynamic expression execution. */
function frame(canvas,xlo,xhi,ylo,yhi,equal=false){
 const g=canvas.getContext('2d'),w=canvas.width,h=canvas.height,pad=48;
 let sx=(w-2*pad)/(xhi-xlo),sy=(h-2*pad)/(yhi-ylo);
 if(equal){sx=sy=Math.min(sx,sy);}
 const ox=w/2-(xlo+xhi)*sx/2,oy=h/2+(ylo+yhi)*sy/2;
 const X=x=>ox+x*sx,Y=y=>oy-y*sy;
 g.fillStyle='#ffffff';g.fillRect(0,0,w,h);
 g.font='14px system-ui';g.lineWidth=1;g.textAlign='center';g.textBaseline='middle';
 const fmt=v=>Number(v.toPrecision(5)).toString();
 for(let i=0;i<=5;i++){
  const x=xlo+(xhi-xlo)*i/5,y=ylo+(yhi-ylo)*i/5;
  g.strokeStyle='#e2e8f0';g.beginPath();g.moveTo(X(x),Y(ylo));g.lineTo(X(x),Y(yhi));g.moveTo(X(xlo),Y(y));g.lineTo(X(xhi),Y(y));g.stroke();
  g.fillStyle='#475569';g.fillText(fmt(x),X(x),Y(ylo)+18);g.textAlign='right';g.fillText(fmt(y),X(xlo)-7,Y(y));g.textAlign='center';
 }
 g.strokeStyle='#64748b';g.beginPath();
 if(xlo<=0&&xhi>=0){g.moveTo(X(0),Y(ylo));g.lineTo(X(0),Y(yhi));}
 if(ylo<=0&&yhi>=0){g.moveTo(X(xlo),Y(0));g.lineTo(X(xhi),Y(0));}g.stroke();
 return {g,X,Y,sx,sy};
}
function exportCanvas(id,name){$(id).toBlob(blob=>{if(!blob)return;const url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=name;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);},'image/png');}
const fields=(prefix,ids)=>Object.fromEntries(ids.map(k=>[k,$(prefix+k).value]));
let plotRevision=0,geoRevision=0;
$('plot-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++plotRevision,out=$('plot-status');$('plot-export').disabled=true;
 try{
  const r=await request('/workspace/plot',fields('plot-',['family','a','b','c','xmin','xmax']));
  if(rev!==plotRevision)return;
  const {g,X,Y}=frame($('plot-canvas'),...r.domain,...r.y_range);
  g.strokeStyle='#2563eb';g.lineWidth=2.8;g.beginPath();let first=true;
  for(const p of r.points){if(p===null){first=true;continue;}const [x,y]=p;if(first){g.moveTo(X(x),Y(y));first=false;}else g.lineTo(X(x),Y(y));}
  g.stroke();out.textContent=r.samples+' échantillons · tracé approximatif';$('plot-export').disabled=false;
 }catch{if(rev===plotRevision){out.textContent='Tracé impossible : vérifier les coefficients et le domaine.';}}
});
$('plot-export').addEventListener('click',()=>exportCanvas('plot-canvas','fonction.png'));
function geoFrame(points){
 const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
 const lo=Math.min(...xs),hi=Math.max(...xs),bottom=Math.min(...ys),top=Math.max(...ys);
 const margin=Math.max((hi-lo),(top-bottom),.001)*.2;
 return frame($('geo-canvas'),lo-margin,hi+margin,bottom-margin,top+margin,true);
}
const fmtGeo=v=>Number(v.toPrecision(7)).toString();
$('triangle-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++geoRevision,out=$('geo-status');$('geo-export').disabled=true;
 try{
  const r=await request('/workspace/triangle',fields('geo-',['ax','ay','bx','by','cx','cy']));
  if(rev!==geoRevision)return;
  const {g,X,Y}=geoFrame(r.points);
  g.strokeStyle='#2563eb';g.lineWidth=3;g.beginPath();r.points.forEach(([x,y],i)=>i?g.lineTo(X(x),Y(y)):g.moveTo(X(x),Y(y)));g.closePath();g.stroke();
  g.fillStyle='#172554';g.font='bold 18px system-ui';r.points.forEach(([x,y],i)=>{g.beginPath();g.arc(X(x),Y(y),4,0,2*Math.PI);g.fill();g.fillText('ABC'[i],X(x)+13,Y(y)-13);});
  out.textContent='Aire exacte : '+r.area_exact+' u²\\nAB ≈ '+fmtGeo(r.lengths[2])+' · BC ≈ '+fmtGeo(r.lengths[0])+' · CA ≈ '+fmtGeo(r.lengths[1])+'\\nPérimètre ≈ '+fmtGeo(r.perimeter)+' u\\nAngles A, B, C ≈ '+r.angles_deg.map(v=>fmtGeo(v)+'°').join(' · ');
  $('geo-export').disabled=false;
 }catch{if(rev===geoRevision)out.textContent='Triangle invalide : coordonnées distinctes et non alignées requises.';}
});
$('circle-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++geoRevision,out=$('geo-status');$('geo-export').disabled=true;
 try{
  const r=await request('/workspace/circle',fields('geo-',['x','y','radius']));
  if(rev!==geoRevision)return;
  const [x,y]=r.center,rad=r.radius,{g,X,Y,sx}=geoFrame([[x-rad,y-rad],[x+rad,y+rad]]);
  g.strokeStyle='#2563eb';g.lineWidth=3;g.beginPath();g.arc(X(x),Y(y),rad*sx,0,2*Math.PI);g.stroke();
  g.beginPath();g.moveTo(X(x),Y(y));g.lineTo(X(x+rad),Y(y));g.stroke();g.fillStyle='#172554';g.fillText('O',X(x)-12,Y(y)-12);
  out.textContent='Rayon exact : '+r.radius_exact+' u\\nAire exacte : '+r.area_pi_factor+' × π u² (≈ '+fmtGeo(r.area)+')\\nCirconférence exacte : '+r.circumference_pi_factor+' × π u (≈ '+fmtGeo(r.circumference)+')';
  $('geo-export').disabled=false;
 }catch{if(rev===geoRevision)out.textContent='Cercle invalide : rayon strictement positif requis.';}
});
$('geo-export').addEventListener('click',()=>exportCanvas('geo-canvas','geometrie.png'));

/* Scientific lab: idealized models and orthographic views. */
let motionRev=0,resistorRev=0,blockRev=0;
$('motion-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++motionRev,out=$('motion-status');$('motion-export').disabled=true;
 try{
  const r=await request('/workspace/lab/motion',fields('motion-',['mass','velocity','acceleration','duration']));
  if(rev!==motionRev)return;
  const ys=r.points.map(p=>p[1]);let ymin=Math.min(...ys),ymax=Math.max(...ys);
  const margin=Math.max((ymax-ymin)*.08,.001);ymin-=margin;ymax+=margin;
  const {g,X,Y}=frame($('motion-canvas'),0,r.points[r.points.length-1][0],ymin,ymax);
  g.strokeStyle='#2563eb';g.lineWidth=3;g.beginPath();r.points.forEach(([x,y],i)=>i?g.lineTo(X(x),Y(y)):g.moveTo(X(x),Y(y)));g.stroke();
  g.fillStyle='#172554';g.font='16px system-ui';g.textAlign='left';g.fillText('Position (m)',8,16);g.textAlign='right';g.fillText('Temps (s)',792,485);
  out.textContent='Déplacement : '+r.displacement_m+' m\\nVitesse finale : '+r.final_velocity_m_s+' m/s\\nForce résultante : '+r.net_force_N+' N\\nÉnergie cinétique finale : '+r.final_energy_J+' J\\nTravail résultant : '+r.net_work_J+' J\\nIdentité travail-énergie vérifiée dans le modèle.';
  $('motion-export').disabled=false;
 }catch{if(rev===motionRev)out.textContent='Simulation impossible : vérifier les paramètres.';}
});
$('motion-export').addEventListener('click',()=>exportCanvas('motion-canvas','mouvement.png'));
$('resistor-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++resistorRev,out=$('resistor-status');
 try{
  const r=await request('/workspace/lab/resistor',fields('resistor-',['voltage','resistance','duration']));
  if(rev!==resistorRev)return;
  out.textContent='I = U / R = '+r.current_A+' A\\nP = U × I = '+r.power_W+' W\\nÉnergie = '+r.energy_J+' J';
 }catch{if(rev===resistorRev)out.textContent='Circuit invalide : résistance et durée positives requises.';}
});
function dimension(g,x1,y1,x2,y2,label,vertical=false){
 g.strokeStyle='#475569';g.fillStyle='#172554';g.lineWidth=1.2;
 g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.stroke();
 const a=Math.atan2(y2-y1,x2-x1);
 for(const [x,y,d] of [[x1,y1,a],[x2,y2,a+Math.PI]]){
  g.beginPath();g.moveTo(x,y);g.lineTo(x+8*Math.cos(d+.45),y+8*Math.sin(d+.45));g.moveTo(x,y);g.lineTo(x+8*Math.cos(d-.45),y+8*Math.sin(d-.45));g.stroke();
 }
 g.save();g.translate((x1+x2)/2,(y1+y2)/2);
 if(vertical)g.rotate(-Math.PI/2);
 g.font='15px system-ui';g.textAlign='center';g.textBaseline='bottom';g.fillText(label,0,-5);g.restore();
}
function drawBlock(r){
 const c=$('block-canvas'),g=c.getContext('2d');
 g.fillStyle='#ffffff';g.fillRect(0,0,c.width,c.height);g.strokeStyle='#0f172a';g.fillStyle='#0f172a';g.font='bold 20px system-ui';g.textAlign='left';g.fillText('Bloc rectangulaire — vues orthogonales',28,35);
 const maxW=Math.max(...r.views.map(v=>v.size[0])),maxH=Math.max(...r.views.map(v=>v.size[1]));
 const scale=Math.min(320/maxW,215/maxH);
 const slots=[[250,205],[250,525],[750,205]],names=['FACE','DESSUS','DROITE'];
 r.views.forEach((v,i)=>{
  const [cx,cy]=slots[i],w=v.size[0]*scale,h=v.size[1]*scale,x=cx-w/2,y=cy-h/2;
  g.strokeStyle='#0f172a';g.lineWidth=2.4;g.strokeRect(x,y,w,h);
  g.fillStyle='#172554';g.font='bold 17px system-ui';g.textAlign='center';g.textBaseline='middle';g.fillText(names[i],cx,cy+130);
  g.strokeStyle='#64748b';g.lineWidth=1;g.beginPath();
  g.moveTo(x,y+h);g.lineTo(x,y+h+29);g.moveTo(x+w,y+h);g.lineTo(x+w,y+h+29);
  g.moveTo(x+w,y);g.lineTo(x+w+29,y);g.moveTo(x+w,y+h);g.lineTo(x+w+29,y+h);g.stroke();
  dimension(g,x,y+h+23,x+w,y+h+23,v.horizontal_mm+' mm');
  dimension(g,x+w+23,y,x+w+23,y+h,v.vertical_mm+' mm',true);
 });
 g.strokeStyle='#64748b';g.lineWidth=1;g.strokeRect(540,405,430,280);g.fillStyle='#172554';g.font='18px system-ui';g.textAlign='left';g.fillText('CARTOUCHE PÉDAGOGIQUE',560,435);
 g.font='15px system-ui';g.fillText('Unités : millimètres',560,470);g.fillText('Échelle visuelle commune',560,500);g.fillText('Échelle imprimée non garantie',560,530);g.fillText('Non destiné à la fabrication',560,560);
}
$('block-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++blockRev,out=$('block-status');$('block-export').disabled=true;
 try{
  const r=await request('/workspace/drawing/block',fields('block-',['length','width','height']));
  if(rev!==blockRev)return;drawBlock(r);
  out.textContent='3 vues cotées · '+r.dimensions.join(' × ')+' mm\\nVolume exact : '+r.volume_mm3+' mm³\\nSurface totale exacte : '+r.surface_mm2+' mm²\\nSchéma pédagogique, échelle imprimée non certifiée.';
  $('block-export').disabled=false;
 }catch{if(rev===blockRev)out.textContent='Dimensions invalides : trois longueurs strictement positives requises.';}
});
$('block-export').addEventListener('click',()=>exportCanvas('block-canvas','plan-bloc.png'));

/* Convex 3D geometry, orthographic CPU renderer. No external engine or GPU lease. */
let scene=null,sceneRevision=0,wire=false,animation=null,lastFrame=null,drag=null;
const sceneCanvas=$('scene-canvas'),sceneCtx=sceneCanvas.getContext('2d');
const radians=v=>v*Math.PI/180;
const normalizedYaw=v=>((v+180)%360+360)%360-180;
function stopScene(){
 if(animation!==null)cancelAnimationFrame(animation);
 animation=null;lastFrame=null;$('scene-play').textContent='Animer';$('scene-play').setAttribute('aria-pressed','false');
}
function sceneInputs(){
 const shape=$('solid-shape').value,box=shape==='box',sphere=shape==='sphere';
 $('solid-label1').textContent=box?'Longueur (mm)':'Diamètre (mm)';
 $('solid-label2').textContent=box?'Profondeur (mm)':'Hauteur (mm)';
 $('solid-field2').hidden=sphere;$('solid-d2').disabled=sphere;
 $('solid-field3').hidden=!box;$('solid-d3').disabled=!box;
}
$('solid-shape').addEventListener('change',sceneInputs);sceneInputs();
function renderScene(){
 const g=sceneCtx,w=sceneCanvas.width,h=sceneCanvas.height;
 g.fillStyle='#ffffff';g.fillRect(0,0,w,h);
 g.fillStyle='#475569';g.font='16px system-ui';g.textAlign='left';g.textBaseline='top';
 g.fillText('Projection orthographique · coordonnées en mm',20,18);
 if(!scene){g.fillText('Créer un solide pour commencer.',20,50);return;}
 const yaw=radians(Number($('scene-yaw').value)),pitch=radians(Number($('scene-pitch').value));
 const cy=Math.cos(yaw),sy=Math.sin(yaw),cx=Math.cos(pitch),sx=Math.sin(pitch);
 function rotate([x,y,z]){const u=cy*x+sy*z,v=-sy*x+cy*z;return [u,cx*y-sx*v,sx*y+cx*v];}
 const radius=Math.max(...scene.vertices.map(p=>Math.hypot(...p)));
 const scale=Math.min(w,h)*.39/radius*Number($('scene-zoom').value);
 const project=p=>[w/2+p[0]*scale,h/2-p[1]*scale,p[2]];
 const rotated=scene.vertices.map(rotate),points=rotated.map(project);
 const depth=scene.faces.map((face,index)=>({face,index,z:face.reduce((sum,i)=>sum+rotated[i][2],0)/face.length})).sort((a,b)=>a.z-b.z);
 g.lineJoin='round';g.lineWidth=1;
 for(const {face} of depth){
  const p=rotated[face[0]],q=rotated[face[1]],r=rotated[face[2]];
  const u=q.map((v,i)=>v-p[i]),v=r.map((v,i)=>v-p[i]);
  const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
  const norm=Math.hypot(...n)||1;
  g.beginPath();face.forEach((i,j)=>{const [x,y]=points[i];if(j)g.lineTo(x,y);else g.moveTo(x,y);});g.closePath();
  if(!wire){
   const light=.35+.6*Math.abs((.25*n[0]+.5*n[1]+.83*n[2])/norm);
   g.fillStyle='rgb('+Math.round(43+100*light)+','+Math.round(91+117*light)+','+Math.round(150+100*light)+')';g.fill();
  }
  g.strokeStyle=wire?'#2563eb':'#334155';g.stroke();
 }
 const axes=[[[1,0,0],'X','#dc2626'],[[0,1,0],'Y','#15803d'],[[0,0,1],'Z','#2563eb']];
 for(const [axis,label,color] of axes){const [x,y]=rotate(axis);g.strokeStyle=color;g.fillStyle=color;g.lineWidth=2;g.beginPath();g.moveTo(65,h-65);g.lineTo(65+x*40,h-65-y*40);g.stroke();g.fillText(label,65+x*47,h-65-y*47);}
}
function sceneButtons(enabled){for(const id of ['scene-play','scene-png','scene-obj'])$(id).disabled=!enabled;}
$('solid-form').addEventListener('submit',async e=>{
 e.preventDefault();stopScene();const rev=++sceneRevision,out=$('scene-status');scene=null;sceneButtons(false);renderScene();
 const shape=$('solid-shape').value,count=shape==='box'?3:shape==='cylinder'?2:1;
 try{
  const r=await request('/workspace/3d/solid',{shape,dimensions:Array.from({length:count},(_,i)=>$('solid-d'+(i+1)).value)});
  if(rev!==sceneRevision)return;scene=r;renderScene();sceneButtons(true);
  out.textContent='Solide créé · '+r.vertices.length+' sommets · '+r.faces.length+' faces\\nVolume théorique : '+(r.volume_exact_mm3===null?r.volume_pi_factor_mm3+' × π':r.volume_exact_mm3)+' mm³\\n'+(r.mesh_approximate?'Surface polygonisée.':'Bloc à faces planes.');
 }catch{if(rev===sceneRevision)out.textContent='Solide invalide : dimensions strictement positives requises.';}
});
for(const id of ['scene-yaw','scene-pitch','scene-zoom'])$(id).addEventListener('input',()=>{stopScene();renderScene();});
function view(yaw,pitch){stopScene();$('scene-yaw').value=String(yaw);$('scene-pitch').value=String(pitch);renderScene();}
$('scene-iso').addEventListener('click',()=>view(45,35.264));
$('scene-front').addEventListener('click',()=>view(0,0));
$('scene-top').addEventListener('click',()=>view(0,90));
$('scene-side').addEventListener('click',()=>view(90,0));
$('scene-wire').addEventListener('click',()=>{wire=!wire;$('scene-wire').setAttribute('aria-pressed',String(wire));renderScene();});
function animateScene(t){
 if(animation===null)return;
 if(!frameDue(t,lastFrame)){animation=requestAnimationFrame(animateScene);return;}
 const dt=lastFrame===null?0:Math.min((t-lastFrame)/1000,.1);lastFrame=t;
 $('scene-yaw').value=String(normalizedYaw(Number($('scene-yaw').value)+dt*Number($('scene-speed').value)));
 renderScene();animation=requestAnimationFrame(animateScene);
}
$('scene-play').addEventListener('click',()=>{
 if(!scene)return;if(animation!==null){stopScene();return;}
 stopOtherAnimations('scene');
 $('scene-play').textContent='Pause';$('scene-play').setAttribute('aria-pressed','true');
 lastFrame=null;animation=requestAnimationFrame(animateScene);
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopScene();});
sceneCanvas.addEventListener('pointerdown',e=>{if(!scene||drag||e.button!==0)return;stopScene();drag={id:e.pointerId,x:e.clientX,y:e.clientY,yaw:Number($('scene-yaw').value),pitch:Number($('scene-pitch').value)};sceneCanvas.setPointerCapture(e.pointerId);});
sceneCanvas.addEventListener('pointermove',e=>{if(!drag||drag.id!==e.pointerId)return;$('scene-yaw').value=String(normalizedYaw(drag.yaw+(e.clientX-drag.x)*.45));$('scene-pitch').value=String(Math.max(-90,Math.min(90,drag.pitch+(e.clientY-drag.y)*.45)));renderScene();});
for(const event of ['pointerup','pointercancel','lostpointercapture'])sceneCanvas.addEventListener(event,e=>{if(drag&&drag.id===e.pointerId)drag=null;});
$('scene-png').addEventListener('click',()=>{if(scene)exportCanvas('scene-canvas','solide-3d.png');});
$('scene-obj').addEventListener('click',()=>{
 if(!scene)return;
 const lines=['# SUPER PROFESSEUR educational mesh; coordinates in mm; not manufacturing approved','o '+scene.shape,...scene.vertices.map(p=>'v '+p.join(' ')),...scene.faces.map(f=>'f '+f.map(i=>i+1).join(' '))];
 const url=URL.createObjectURL(new Blob([lines.join('\\n')+'\\n'],{type:'text/plain'})),a=document.createElement('a');a.href=url;a.download='solide-3d.obj';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
renderScene();
let trajectoryRev=0;
$('trajectory-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++trajectoryRev,out=$('trajectory-status');$('trajectory-export').disabled=true;
 try{
  const r=await request('/workspace/lab/projectile',fields('trajectory-',['speed','angle','gravity']));
  if(rev!==trajectoryRev)return;
  const {g,X,Y}=frame($('trajectory-canvas'),0,r.range_m*1.05,0,r.peak_m*1.15);
  g.strokeStyle='#2563eb';g.lineWidth=3;g.beginPath();r.points.forEach(([x,y],i)=>i?g.lineTo(X(x),Y(y)):g.moveTo(X(x),Y(y)));g.stroke();
  out.textContent='Portée ≈ '+fmtGeo(r.range_m)+' m\\nHauteur maximale ≈ '+fmtGeo(r.peak_m)+' m\\nDurée ≈ '+fmtGeo(r.duration_s)+' s';
  $('trajectory-export').disabled=false;
 }catch{if(rev===trajectoryRev)out.textContent='Trajectoire invalide : angle entre 0 et 90° exclus, vitesse et gravité positives.';}
});
$('trajectory-export').addEventListener('click',()=>exportCanvas('trajectory-canvas','trajectoire.png'));

/* Multi-part educational scenes with bounded server validation and local playback. */
let assemblyParts=[],assemblyScene=null,assemblyRevision=0,assemblyAnimation=null,assemblyLast=null,assemblyBusy=false;
const assemblyColors=['#60a5fa','#f59e0b','#34d399','#a78bfa','#f87171','#38bdf8','#a3e635','#94a3b8'];
const assemblyCanvas=$('assembly-canvas'),assemblyCtx=assemblyCanvas.getContext('2d');
function assemblyPose(){
 const t=Number($('assembly-time').value)/100,vertices=[],faces=[];
 if(!assemblyScene)return {vertices,faces};
 assemblyScene.parts.forEach((p,j)=>{
  const offset=vertices.length,angle=radians(t*p.end_yaw_deg),c=Math.cos(angle),s=Math.sin(angle);
  const [px,py,pz]=p.start.map((v,i)=>(1-t)*v+t*p.end[i]);
  for(const [x,y,z] of p.mesh.vertices)vertices.push([c*x+s*z+px,y+py,-s*x+c*z+pz]);
  for(const face of p.mesh.faces)faces.push({indices:face.map(i=>i+offset),part:j});
 });
 return {vertices,faces};
}
function drawAssembly(){
 const g=assemblyCtx,w=assemblyCanvas.width,h=assemblyCanvas.height;
 g.fillStyle='#ffffff';g.fillRect(0,0,w,h);g.fillStyle='#334155';g.font='18px system-ui';g.textAlign='left';g.textBaseline='top';
 g.fillText('Assemblage pédagogique · mm',18,18);
 const t=Number($('assembly-time').value);$('assembly-time-label').textContent=Number(t.toFixed(1))+' %';
 if(!assemblyScene){g.fillText('Ajoute une pièce ou charge l’exemple.',18,50);return;}
 const pose=assemblyPose(),yaw=radians(Number($('assembly-yaw').value)),pitch=radians(Number($('assembly-pitch').value)),c=Math.cos(yaw),s=Math.sin(yaw),cx=Math.cos(pitch),sx=Math.sin(pitch);
 const scale=Math.min(w,h)*.40/assemblyScene.camera_radius;
 const points=pose.vertices.map(([x,y,z])=>{const a=c*x+s*z,b=-s*x+c*z;return [w/2+a*scale,h/2-(cx*y-sx*b)*scale,sx*y+cx*b];});
 const sorted=pose.faces.map(f=>({...f,z:f.indices.reduce((sum,i)=>sum+points[i][2],0)/f.indices.length})).sort((a,b)=>a.z-b.z);
 g.lineJoin='round';g.lineWidth=1;g.strokeStyle='#334155';
 for(const f of sorted){g.beginPath();f.indices.forEach((i,j)=>{const [x,y]=points[i];if(j)g.lineTo(x,y);else g.moveTo(x,y);});g.closePath();g.fillStyle=assemblyColors[f.part];g.fill();g.stroke();}
 assemblyScene.parts.forEach((p,i)=>{g.fillStyle=assemblyColors[i];g.fillRect(18,52+i*22,13,13);g.fillStyle='#334155';g.fillText('Pièce '+p.id,38,50+i*22);});
}
function stopAssembly(){
 if(assemblyAnimation!==null)cancelAnimationFrame(assemblyAnimation);
 assemblyAnimation=null;assemblyLast=null;$('assembly-play').setAttribute('aria-pressed','false');$('assembly-play').textContent='Lire';
}
function assemblyControls(){
 const ready=!!assemblyScene&&!assemblyBusy;
 for(const id of ['assembly-play','assembly-reset','assembly-png','assembly-obj','assembly-json'])$(id).disabled=!ready;
 $('assembly-apply').disabled=assemblyBusy;$('assembly-demo').disabled=assemblyBusy;$('assembly-remove').disabled=assemblyBusy||$('assembly-select').value==='new';
}
function fillAssemblySelect(value='new'){
 $('assembly-select').replaceChildren(option('new'),...assemblyParts.map((p,i)=>{const n=option(String(i));n.textContent='Pièce '+(i+1)+' — '+({box:'bloc',sphere:'sphère',cylinder:'cylindre'}[p.shape]);return n;}));
 $('assembly-select').options[0].textContent='Nouvelle pièce';$('assembly-select').value=value;assemblyControls();
}
function selectAssembly(){
 const p=assemblyParts[Number($('assembly-select').value)];
 if(p){$('assembly-shape').value=p.shape;$('assembly-dimensions').value=p.dimensions.join(';');$('assembly-position').value=p.position.join(';');$('assembly-displacement').value=p.displacement.join(';');$('assembly-rotation').value=p.rotation;}
 assemblyControls();
}
$('assembly-select').addEventListener('change',selectAssembly);
async function commitAssembly(parts,selection='new'){
 stopAssembly();const rev=++assemblyRevision,out=$('assembly-status');assemblyBusy=true;assemblyControls();
 try{
  const r=parts.length?await request('/workspace/3d/assembly',{parts}):null;
  if(rev!==assemblyRevision)return;
  assemblyParts=parts;assemblyScene=r;$('assembly-time').value='0';fillAssemblySelect(selection);
  out.textContent=parts.length?parts.length+' pièce(s) · deux images clés par pièce.':'Scène vide.';
  drawAssembly();
 }catch{if(rev===assemblyRevision)out.textContent='Scène refusée : vérifie les dimensions, coordonnées et limites. Ancienne scène conservée.';}
 finally{if(rev===assemblyRevision){assemblyBusy=false;assemblyControls();}}
}
const splitVector=id=>$(id).value.split(';').map(s=>s.trim());
$('assembly-form').addEventListener('submit',e=>{
 e.preventDefault();if(assemblyBusy)return;
 const p={shape:$('assembly-shape').value,dimensions:splitVector('assembly-dimensions'),position:splitVector('assembly-position'),displacement:splitVector('assembly-displacement'),rotation:$('assembly-rotation').value.trim()};
 const selected=$('assembly-select').value,parts=assemblyParts.slice();
 if(selected==='new'){if(parts.length>=8){$('assembly-status').textContent='Limite de huit pièces.';return;}parts.push(p);}
 else parts[Number(selected)]=p;
 void commitAssembly(parts,String(selected==='new'?parts.length-1:Number(selected)));
});
$('assembly-remove').addEventListener('click',()=>{if(assemblyBusy||$('assembly-select').value==='new')return;const parts=assemblyParts.slice();parts.splice(Number($('assembly-select').value),1);void commitAssembly(parts);});
$('assembly-clear').addEventListener('click',()=>{if(assemblyParts.length&&!window.confirm('Effacer la scène actuelle ?'))return;void commitAssembly([]);});
$('assembly-demo').addEventListener('click',()=>{
 if(assemblyParts.length&&!window.confirm('Remplacer la scène actuelle ?'))return;
 void commitAssembly([
  {shape:'box',dimensions:['80','50','12'],position:['0','-6','0'],displacement:['0','0','0'],rotation:'0'},
  {shape:'cylinder',dimensions:['24','36'],position:['0','18','0'],displacement:['0','35','0'],rotation:'90'},
  {shape:'box',dimensions:['48','40','8'],position:['0','40','0'],displacement:['0','65','0'],rotation:'35'}
 ]);
});
for(const id of ['assembly-yaw','assembly-pitch'])$(id).addEventListener('input',drawAssembly);
$('assembly-time').addEventListener('input',()=>{stopAssembly();drawAssembly();});
$('assembly-reset').addEventListener('click',()=>{stopAssembly();$('assembly-time').value='0';drawAssembly();});
let assemblyProgress=0;
function animateAssembly(t){
 if(assemblyAnimation===null)return;
 if(!frameDue(t,assemblyLast)){assemblyAnimation=requestAnimationFrame(animateAssembly);return;}
 const dt=assemblyLast===null?0:Math.min(.1,(t-assemblyLast)/1000);assemblyLast=t;
 assemblyProgress=Math.min(100,assemblyProgress+dt*100/Number($('assembly-duration').value));
 $('assembly-time').value=String(assemblyProgress);drawAssembly();
 if(assemblyProgress>=100){stopAssembly();return;}
 assemblyAnimation=requestAnimationFrame(animateAssembly);
}
$('assembly-play').addEventListener('click',()=>{
 if(!assemblyScene||assemblyBusy)return;if(assemblyAnimation!==null){stopAssembly();return;}
 stopOtherAnimations('assembly');
 if(Number($('assembly-time').value)>=100)$('assembly-time').value='0';
 assemblyProgress=Number($('assembly-time').value);assemblyLast=null;$('assembly-play').textContent='Pause';$('assembly-play').setAttribute('aria-pressed','true');assemblyAnimation=requestAnimationFrame(animateAssembly);
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopAssembly();});
function assemblyDownload(content,name,type){
 const url=URL.createObjectURL(new Blob([content],{type})),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('assembly-png').addEventListener('click',()=>{if(assemblyScene)exportCanvas('assembly-canvas','assemblage.png');});
$('assembly-obj').addEventListener('click',()=>{
 if(!assemblyScene)return;const pose=assemblyPose(),lines=['# Educational assembly; coordinates in mm; current pose; no manufacturing approval',...pose.vertices.map(p=>'v '+p.join(' '))];
 let last=-1;for(const f of pose.faces){if(last!==f.part){lines.push('o piece_'+(f.part+1));last=f.part;}lines.push('f '+f.indices.map(i=>i+1).join(' '));}
 assemblyDownload(lines.join('\\n')+'\\n','assemblage.obj','text/plain');
});
$('assembly-json').addEventListener('click',()=>{
 if(assemblyScene)assemblyDownload(JSON.stringify({format:'super-professeur-assembly-v1',unit:'mm',parts:assemblyParts,duration_s:Number($('assembly-duration').value),manufacturing_approved:false},null,2),'assemblage.json','application/json');
});
fillAssemblySelect();drawAssembly();

/* SVG is built with fixed element names and numeric coordinates; labels use textContent. */
const tubeSvg=$('tube-svg'),svgNS='http://www.w3.org/2000/svg';
function tubeElement(tag,attrs={},value=null,parent=tubeSvg){
 const el=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));
 if(value!==null)el.textContent=value;parent.append(el);return el;
}
function drawTube(r){
 tubeSvg.replaceChildren();
 const el=(tag,attrs={},value=null)=>tubeElement(tag,attrs,value);
 const line=(x1,y1,x2,y2,extra={})=>el('line',{x1,y1,x2,y2,stroke:'#334155','stroke-width':1.5,...extra});
 const text=(x,y,value,extra={})=>el('text',{x,y,fill:'#172554','font-family':'sans-serif','font-size':16,...extra},value);
 el('rect',{width:1000,height:580,fill:'#ffffff'});
 text(24,34,'TUBE DROIT — COUPE AXIALE ET VUE EN BOUT',{'font-size':20,'font-weight':'bold'});
 const defs=el('defs'),pattern=tubeElement('pattern',{id:'tube-hatch',patternUnits:'userSpaceOnUse',width:9,height:9,patternTransform:'rotate(45)'},null,defs);
 tubeElement('path',{d:'M0 0 V9',stroke:'#64748b','stroke-width':1.2},null,pattern);
 const [d,i,l]=r.size,k=Math.min(430/l,250/d),w=l*k,R=d*k/2,q=i*k/2,cy=240,x=300-w/2,cx=790;
 const material={fill:'url(#tube-hatch)',stroke:'#0f172a','stroke-width':1.8};
 el('rect',{x,y:cy-R,width:w,height:R-q,...material});
 el('rect',{x,y:cy+q,width:w,height:R-q,...material});
 line(x-20,cy,x+w+20,cy,{'stroke-dasharray':'12 5 2 5'});
 el('circle',{cx,cy,r:R,...material});
 el('circle',{cx,cy,r:q,fill:'#ffffff',stroke:'#0f172a','stroke-width':1.8});
 line(cx-R-12,cy,cx+R+12,cy,{'stroke-dasharray':'12 5 2 5'});
 line(cx,cy-R-12,cx,cy+R+12,{'stroke-dasharray':'12 5 2 5'});
 function dim(x1,y1,x2,y2,label,tx,ty){
  line(x1,y1,x2,y2);const ang=Math.atan2(y2-y1,x2-x1);
  for(const [ax,ay,a] of [[x1,y1,ang],[x2,y2,ang+Math.PI]]){
   for(const delta of [-.4,.4])line(ax,ay,ax+7*Math.cos(a+delta),ay+7*Math.sin(a+delta));
  }
  text(tx,ty,label,{'text-anchor':'middle'});
 }
 const bottom=cy+R+36;
 line(x,cy+R,x,bottom+8);line(x+w,cy+R,x+w,bottom+8);
 dim(x,bottom,x+w,bottom,'L = '+r.dimensions[2]+' mm',300,bottom+23);
 text(300,423,'COUPE AXIALE A–A',{'text-anchor':'middle','font-weight':'bold'});
 text(cx,423,'VUE EN BOUT',{'text-anchor':'middle','font-weight':'bold'});
 text(cx,447,'Ø ext. '+r.dimensions[0]+' mm · Ø int. '+r.dimensions[1]+' mm',{'text-anchor':'middle','font-size':14});
 text(24,475,'Épaisseur de paroi : '+r.wall_mm+' mm');
 el('rect',{x:24,y:493,width:952,height:65,fill:'none',stroke:'#64748b'});
 text(38,517,'SUPER PROFESSEUR · Plan pédagogique · Unités mm');
 text(38,542,'Échelle visuelle commune — impression non certifiée — non destiné à la fabrication',{'font-size':14});
}
let tubeRev=0,tubeResult=null;
$('tube-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++tubeRev,out=$('tube-status');tubeResult=null;$('tube-export').disabled=true;tubeSvg.replaceChildren();
 try{const r=await request('/workspace/drawing/tube',fields('tube-',['outer','inner','length']));
  if(rev!==tubeRev)return;drawTube(r);tubeResult=r;
  out.textContent='Paroi exacte : '+r.wall_mm+' mm\\nSection de matière : '+r.area_pi_factor_mm2+' × π mm²\\nVolume : '+r.volume_pi_factor_mm3+' × π mm³\\nSurface totale : '+r.surface_pi_factor_mm2+' × π mm²';
  $('tube-export').disabled=false;
 }catch{if(rev===tubeRev)out.textContent='Tube invalide : dimensions positives et diamètre intérieur inférieur au diamètre extérieur.';}
});
$('tube-export').addEventListener('click',()=>{
 if(tubeResult)assemblyDownload(new XMLSerializer().serializeToString(tubeSvg),'coupe-tube.svg','image/svg+xml');
});
/* Angles are measured from the normal. Ray lengths are schematic, not optical paths. */
function drawOptics(r){
 const c=$('optics-canvas'),g=c.getContext('2d'),x=c.width/2,y=c.height/2,len=180;
 g.fillStyle='#eff6ff';g.fillRect(0,0,c.width,y);g.fillStyle='#ecfdf5';g.fillRect(0,y,c.width,y);
 g.strokeStyle='#334155';g.lineWidth=2;g.beginPath();g.moveTo(0,y);g.lineTo(c.width,y);g.stroke();
 g.setLineDash([7,6]);g.beginPath();g.moveTo(x,30);g.lineTo(x,c.height-30);g.stroke();g.setLineDash([]);
 g.font='17px system-ui';g.textBaseline='top';g.textAlign='left';g.fillStyle='#334155';g.fillText('Milieu 1 · n = '+r.n1,20,20);g.fillText('Milieu 2 · n = '+r.n2,20,c.height-35);g.fillText('Normale',x+12,28);
 function ray(x1,y1,x2,y2,color){
  g.strokeStyle=color;g.lineWidth=3;g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);g.stroke();
  const a=Math.atan2(y2-y1,x2-x1),mx=(x1+x2)/2,my=(y1+y2)/2;
  g.beginPath();g.moveTo(mx-12*Math.cos(a-.45),my-12*Math.sin(a-.45));g.lineTo(mx,my);g.lineTo(mx-12*Math.cos(a+.45),my-12*Math.sin(a+.45));g.stroke();
 }
 const a=radians(r.incidence_deg);
 ray(x-len*Math.sin(a),y-len*Math.cos(a),x,y,'#2563eb');
 ray(x,y,x+len*Math.sin(a),y-len*Math.cos(a),'#dc2626');
 if(r.refraction_deg!==null){const b=radians(r.refraction_deg);ray(x,y,x+len*Math.sin(b),y+len*Math.cos(b),'#15803d');}
 g.fillStyle='#2563eb';g.fillText('Incident',20,60);g.fillStyle='#dc2626';g.fillText('Réfléchi',20,84);
 g.fillStyle='#15803d';g.fillText(r.total_internal_reflection?'Réflexion totale interne':'Réfracté',20,y+20);
}
let opticsRev=0;
$('optics-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++opticsRev,out=$('optics-status');$('optics-export').disabled=true;
 const c=$('optics-canvas');c.getContext('2d').clearRect(0,0,c.width,c.height);
 try{const r=await request('/workspace/lab/optics',fields('optics-',['n1','n2','incidence']));
  if(rev!==opticsRev)return;drawOptics(r);
  out.textContent='Réflexion : '+fmtGeo(r.reflection_deg)+'°\\n'+(r.total_internal_reflection?'Réflexion totale interne — aucun rayon transmis.':'Réfraction ≈ '+fmtGeo(r.refraction_deg)+'°')+(r.critical_deg===null?'':'\\nAngle critique ≈ '+fmtGeo(r.critical_deg)+'°');
  $('optics-export').disabled=false;
 }catch{if(rev===opticsRev)out.textContent='Paramètres invalides : indices de 1 à 10, incidence de 0 à moins de 90°.';}
});
$('optics-export').addEventListener('click',()=>exportCanvas('optics-canvas','optique.png'));

/* Chemistry reference is loaded from the same origin, no network dependency. */
async function loadElements(){
 const out=$('element-status');
 try{
  const response=await fetch('/workspace/chemistry/elements',{cache:'no-store'});if(!response.ok)throw Error('reference');
  const r=await response.json(),lookup=new Map(r.elements.map(e=>[e.symbol,e])),grid=$('periodic-grid');
  for(const row of r.rows)for(const symbol of row){
   if(!symbol){grid.append(document.createElement('span'));continue;}
   const e=lookup.get(symbol),b=document.createElement('button');b.type='button';b.textContent=e.symbol;b.title=e.atomic_number+' · '+e.symbol;b.setAttribute('aria-label',e.symbol+' · numéro '+e.atomic_number);b.setAttribute('aria-pressed','false');
   b.addEventListener('click',()=>{grid.querySelectorAll('[aria-pressed=true]').forEach(x=>x.setAttribute('aria-pressed','false'));b.setAttribute('aria-pressed','true');out.textContent=e.symbol+' · Z = '+e.atomic_number+' · '+(e.mass_g_mol===null?'Masse non renseignée':'Masse molaire ≈ '+e.mass_g_mol+' g/mol');});
   grid.append(b);
  }
  out.textContent=r.elements.length+' éléments · '+r.mass_coverage+' masses de référence.';
 }catch{out.textContent='Référence indisponible.';}
}
void loadElements();
let molarRev=0,balanceRev=0;
$('molar-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++molarRev,out=$('molar-status');
 try{const r=await request('/workspace/chemistry/solution',fields('molar-',['formula','mass','volume']));
  if(rev!==molarRev)return;out.textContent='Masse molaire ≈ '+fmtGeo(r.mass_g_mol)+' g/mol\\nQuantité ≈ '+fmtGeo(r.amount_mol)+' mol\\nConcentration ≈ '+fmtGeo(r.concentration_mol_L)+' mol/L';
 }catch{if(rev===molarRev)out.textContent='Formule, masse de référence ou quantités non prises en charge.';}
});
$('balance-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++balanceRev,out=$('balance-status');
 const split=id=>$(id).value.split('+').map(s=>s.trim());
 try{const r=await request('/workspace/chemistry/balance',{reactants:split('balance-left'),products:split('balance-right')});
  if(rev!==balanceRev)return;
  const format=(list,offset)=>list.map((s,i)=>(r.coefficients[offset+i]===1?'':r.coefficients[offset+i]+' ')+s).join(' + ');
  out.textContent=format(r.reactants,0)+' → '+format(r.products,r.reactants.length)+'\\nAtomes conservés : '+Object.entries(r.atoms_each_side).map(([k,v])=>k+' = '+v).join(' · ');
 }catch{if(rev===balanceRev)out.textContent='Pas d’équilibrage positif unique pris en charge. Vérifie les espèces et la formule.';}
});
let moleculeModel=null,moleculeRev=0,moleculeFrame=null,moleculeLast=null,moleculeYaw=25;
function stopMolecule(){
 if(moleculeFrame!==null)cancelAnimationFrame(moleculeFrame);
 moleculeFrame=null;moleculeLast=null;$('molecule-play').textContent='Animer';$('molecule-play').setAttribute('aria-pressed','false');
}
function drawMolecule(){
 const c=$('molecule-canvas'),g=c.getContext('2d'),w=c.width,h=c.height;
 g.fillStyle='#ffffff';g.fillRect(0,0,w,h);if(!moleculeModel)return;
 const a=radians(Number($('molecule-angle').value)),b=.30,scale=105,colors={H:'#e2e8f0',O:'#ef4444',C:'#334155',N:'#2563eb'};
 const p=moleculeModel.atoms.map(([s,x,y,z])=>{const u=Math.cos(a)*x+Math.sin(a)*z,v=-Math.sin(a)*x+Math.cos(a)*z;return {s,x:w/2+u*scale,y:h/2-(Math.cos(b)*y-Math.sin(b)*v)*scale,z:Math.sin(b)*y+Math.cos(b)*v};});
 for(const [i,j,order] of moleculeModel.bonds){
  const A=p[i],B=p[j],dx=B.x-A.x,dy=B.y-A.y,l=Math.hypot(dx,dy)||1;
  g.strokeStyle='#64748b';g.lineWidth=7;g.lineCap='round';
  for(const k of order===2?[-5,5]:[0]){g.beginPath();g.moveTo(A.x-k*dy/l,A.y+k*dx/l);g.lineTo(B.x-k*dy/l,B.y+k*dx/l);g.stroke();}
 }
 for(const q of p.slice().sort((a,b)=>a.z-b.z)){
  const r=q.s==='H'?19:31;g.beginPath();g.arc(q.x,q.y,r,0,2*Math.PI);g.fillStyle=colors[q.s];g.fill();g.strokeStyle='#475569';g.lineWidth=1.5;g.stroke();g.font='bold 19px system-ui';g.textAlign='center';g.textBaseline='middle';g.fillStyle=q.s==='H'?'#0f172a':'#fff';g.fillText(q.s,q.x,q.y);
 }
}
$('molecule-form').addEventListener('submit',async e=>{
 e.preventDefault();stopMolecule();const rev=++moleculeRev,out=$('molecule-status');moleculeModel=null;drawMolecule();$('molecule-play').disabled=true;$('molecule-png').disabled=true;
 try{const r=await request('/workspace/chemistry/molecule',{name:$('molecule-name').value});
  if(rev!==moleculeRev)return;moleculeModel=r;drawMolecule();out.textContent=r.formula+' · '+r.atoms.length+' atomes · '+r.bonds.length+' connexions · modèle schématique';$('molecule-play').disabled=false;$('molecule-png').disabled=false;
 }catch{if(rev===moleculeRev)out.textContent='Modèle indisponible.';}
});
$('molecule-angle').addEventListener('input',()=>{stopMolecule();drawMolecule();});
function animateMolecule(t){
 if(moleculeFrame===null)return;
 if(!frameDue(t,moleculeLast)){moleculeFrame=requestAnimationFrame(animateMolecule);return;}
 const dt=moleculeLast===null?0:Math.min(.1,(t-moleculeLast)/1000);moleculeLast=t;moleculeYaw=normalizedYaw(moleculeYaw+dt*45);$('molecule-angle').value=String(moleculeYaw);drawMolecule();moleculeFrame=requestAnimationFrame(animateMolecule);
}
$('molecule-play').addEventListener('click',()=>{
 if(!moleculeModel)return;if(moleculeFrame!==null){stopMolecule();return;}
 stopOtherAnimations('molecule');
 moleculeYaw=Number($('molecule-angle').value);moleculeLast=null;$('molecule-play').textContent='Pause';$('molecule-play').setAttribute('aria-pressed','true');moleculeFrame=requestAnimationFrame(animateMolecule);
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopMolecule();});
$('molecule-png').addEventListener('click',()=>{if(moleculeModel)exportCanvas('molecule-canvas','molecule.png');});

/* Biology illustrations use fixed shapes; not to anatomical scale. */
let cellModel=null,cellRev=0;
function drawCell(){
 const c=$('cell-canvas'),g=c.getContext('2d');
 g.fillStyle='#ffffff';g.fillRect(0,0,c.width,c.height);if(!cellModel)return;
 const plant=cellModel.kind==='plant',selected=$('cell-organelle').value;
 const zoom=Number($('cell-zoom').value);
 g.save();g.translate(400,220);g.scale(zoom,zoom);g.translate(-400,-220);
 function oval(id,x,y,rx,ry,color){
  g.beginPath();g.ellipse(x,y,rx,ry,0,0,2*Math.PI);g.fillStyle=color;g.fill();g.strokeStyle=id===selected?'#dc2626':'#334155';g.lineWidth=id===selected?5:2;g.stroke();
 }
 function rect(id,x,y,w,h,color){
  g.fillStyle=color;g.fillRect(x,y,w,h);g.strokeStyle=id===selected?'#dc2626':'#334155';g.lineWidth=id===selected?5:2;g.strokeRect(x,y,w,h);
 }
 if(plant){rect('wall',112,53,576,334,'#bbf7d0');rect('membrane',126,67,548,306,'#f0fdf4');oval('vacuole',440,230,169,105,'#bae6fd');}
 else oval('membrane',400,220,278,166,'#fef3c7');
 oval('nucleus',plant?244:400,205,65,58,'#c4b5fd');
 for(const [x,y] of [[205,112],[570,315]]){oval('mitochondria',x,y,41,20,'#fdba74');g.strokeStyle='#9a3412';g.lineWidth=2;g.beginPath();for(let i=0;i<8;i++){const xx=x-28+i*8,yy=y+(i%2?8:-8);if(i)g.lineTo(xx,yy);else g.moveTo(xx,yy);}g.stroke();}
 if(plant)for(const [x,y] of [[545,110],[170,310],[625,180]])oval('chloroplast',x,y,35,16,'#86efac');
 for(let i=0;i<4;i++){g.strokeStyle=selected==='golgi'?'#dc2626':'#a855f7';g.lineWidth=5;g.beginPath();g.ellipse(plant?260:535,290+i*8,35,10,0,0,Math.PI);g.stroke();}
 for(let i=0;i<4;i++){g.strokeStyle=selected==='er'?'#dc2626':'#0f766e';g.lineWidth=4;g.beginPath();g.ellipse(plant?245:400,205,78+i*8,65+i*5,0,Math.PI,1.55*Math.PI);g.stroke();}
 for(const [x,y] of [[170,190],[235,250],[319,324],[600,245],[455,105],[315,110]])oval('ribosomes',x,y,4,4,'#475569');
 g.restore();
 g.fillStyle='#334155';g.font='16px system-ui';g.textAlign='left';g.textBaseline='top';g.fillText('Schéma '+(plant?'végétal':'animal')+' · non à l’échelle',16,13);
}
function describeCell(){
 const organ=cellModel?.organelles.find(o=>o.id===$('cell-organelle').value);
 if(organ)$('cell-status').textContent=organ.name+' — '+organ.role;
 drawCell();
}
$('cell-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++cellRev,out=$('cell-status');cellModel=null;$('cell-organelle').disabled=true;$('cell-png').disabled=true;drawCell();
 try{const r=await request('/workspace/biology/cell',{kind:$('cell-kind').value});if(rev!==cellRev)return;cellModel=r;
  $('cell-organelle').replaceChildren(...r.organelles.map(o=>{const n=option(o.id);n.textContent=o.name;return n;}));$('cell-organelle').disabled=false;$('cell-png').disabled=false;describeCell();
 }catch{if(rev===cellRev)out.textContent='Modèle indisponible.';}
});
$('cell-organelle').addEventListener('change',describeCell);$('cell-zoom').addEventListener('input',drawCell);
$('cell-png').addEventListener('click',()=>{if(cellModel)exportCanvas('cell-canvas','cellule.png');});
let crossRev=0;
$('cross-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++crossRev,out=$('cross-status'),grid=$('cross-grid');
 try{const r=await request('/workspace/biology/cross',{parent1:$('cross-p1').value,parent2:$('cross-p2').value});if(rev!==crossRev)return;
  const values=['×',...r.gametes[1],r.gametes[0][0],...r.squares[0],r.gametes[0][1],...r.squares[1]];
  grid.replaceChildren(...values.map((v,i)=>{const n=document.createElement('span');n.textContent=v;if([4,5,7,8].includes(i))n.dataset.offspring='true';return n;}));
  out.textContent='Génotypes : '+Object.entries(r.genotype_probabilities).map(([k,v])=>k+' = '+v).join(' · ')+'\\nPhénotype dominant : '+r.phenotype_probabilities.dominant+' ; récessif : '+r.phenotype_probabilities.recessive;
 }catch{if(rev===crossRev){grid.replaceChildren();out.textContent='Croisement invalide.';}}
});
let bioReference=null,mitosisTimer=null;
function drawMitosis(){
 if(!bioReference)return;
 const step=Number($('mitosis-step').value),info=bioReference.mitosis[step],c=$('mitosis-canvas'),g=c.getContext('2d');
 g.fillStyle='#ffffff';g.fillRect(0,0,c.width,c.height);
 function boundary(x,y,rx,ry,color){g.beginPath();g.ellipse(x,y,rx,ry,0,0,2*Math.PI);g.fillStyle=color;g.fill();g.strokeStyle='#475569';g.lineWidth=2;g.stroke();}
 function chrom(x,y){g.strokeStyle='#7c3aed';g.lineWidth=5;g.lineCap='round';g.beginPath();g.moveTo(x-8,y-13);g.lineTo(x+8,y+13);g.moveTo(x+8,y-13);g.lineTo(x-8,y+13);g.stroke();}
 function chromatid(x,y,dir){g.strokeStyle='#7c3aed';g.lineWidth=5;g.lineCap='round';g.beginPath();g.moveTo(x+dir*11,y-13);g.lineTo(x,y);g.lineTo(x+dir*11,y+13);g.stroke();}
 if(step===5){boundary(245,190,132,126,'#fef3c7');boundary(555,190,132,126,'#fef3c7');}
 else boundary(400,190,275,145,'#fef3c7');
 if(step===0)boundary(400,190,100,85,'#ddd6fe');
 if(step>=4){const offset=step===5?155:135;boundary(400-offset,190,74,76,'#ddd6fe');boundary(400+offset,190,74,76,'#ddd6fe');}
 if(step<=2){
  const positions=step===2?[[400,135],[400,190],[400,245]]:[[365,153],[430,173],[395,231]];
  for(const [x,y] of positions){if(step>0){g.strokeStyle='#94a3b8';g.lineWidth=1;g.beginPath();g.moveTo(180,190);g.lineTo(x,y);g.lineTo(620,190);g.stroke();}chrom(x,y);}
 }else{
  const offset=step===5?155:step===4?135:100;
  for(const y of [145,190,235])for(const dir of [-1,1]){const x=400+dir*offset;if(step===3){g.strokeStyle='#94a3b8';g.lineWidth=1;g.beginPath();g.moveTo(400+dir*220,190);g.lineTo(x,y);g.stroke();}chromatid(x,y,dir);}
 }
 g.fillStyle='#334155';g.font='bold 18px system-ui';g.textAlign='center';g.textBaseline='top';g.fillText(info.name,400,14);
 $('mitosis-status').textContent=(step+1)+'/6 · '+info.name+' — '+info.description;
}
function stopMitosis(){
 if(mitosisTimer!==null)clearInterval(mitosisTimer);
 mitosisTimer=null;$('mitosis-play').textContent='Lire';$('mitosis-play').setAttribute('aria-pressed','false');
}
$('mitosis-step').addEventListener('input',()=>{stopMitosis();drawMitosis();});
$('mitosis-play').addEventListener('click',()=>{
 if(!bioReference)return;if(mitosisTimer!==null){stopMitosis();return;}
 stopOtherAnimations('mitosis');
 if(Number($('mitosis-step').value)===5){$('mitosis-step').value='0';drawMitosis();}
 $('mitosis-play').textContent='Pause';$('mitosis-play').setAttribute('aria-pressed','true');
 mitosisTimer=setInterval(()=>{const n=Number($('mitosis-step').value)+1;$('mitosis-step').value=String(Math.min(n,5));drawMitosis();if(n>=5)stopMitosis();},1100);
});
$('mitosis-png').addEventListener('click',()=>{if(bioReference)exportCanvas('mitosis-canvas','mitose.png');});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopMitosis();});
function drawDNA(){
 if(!bioReference)return;
 const c=$('dna-canvas'),g=c.getContext('2d'),r=bioReference.dna,a=radians(Number($('dna-angle').value));
 g.fillStyle='#fff';g.fillRect(0,0,c.width,c.height);
 const p=[[],[]],colors={A:'#15803d',T:'#dc2626',G:'#2563eb',C:'#a16207'};
 for(let k=0;k<2;k++)for(let i=0;i<r.strand.length;i++){
  const angle=a+i*Math.PI/5+k*Math.PI;
  p[k].push({x:400+105*Math.cos(angle),y:45+i*31,z:Math.sin(angle),base:(k?r.complement:r.strand)[i]});
 }
 for(let i=0;i<p[0].length;i++){g.strokeStyle='#94a3b8';g.lineWidth=3;g.beginPath();g.moveTo(p[0][i].x,p[0][i].y);g.lineTo(p[1][i].x,p[1][i].y);g.stroke();}
 for(let k=0;k<2;k++){g.strokeStyle=k?'#0d9488':'#7c3aed';g.lineWidth=5;g.beginPath();p[k].forEach((q,i)=>i?g.lineTo(q.x,q.y):g.moveTo(q.x,q.y));g.stroke();}
 for(const q of p.flat().sort((a,b)=>a.z-b.z)){g.fillStyle=colors[q.base];g.beginPath();g.arc(q.x,q.y,12,0,2*Math.PI);g.fill();g.fillStyle='#fff';g.font='bold 13px system-ui';g.textAlign='center';g.textBaseline='middle';g.fillText(q.base,q.x,q.y);}
 $('dna-status').textContent='5′ '+r.strand+' 3′\\n3′ '+r.complement+' 5′ · Paires A–T et G–C';
}
$('dna-angle').addEventListener('input',drawDNA);
$('dna-png').addEventListener('click',()=>{if(bioReference)exportCanvas('dna-canvas','adn.png');});
async function loadBiology(){
 try{const r=await fetch('/workspace/biology/reference',{cache:'no-store'});if(!r.ok)throw Error('reference');
  bioReference=await r.json();for(const id of ['mitosis-step','mitosis-play','mitosis-png','dna-angle','dna-png'])$(id).disabled=false;drawMitosis();drawDNA();
 }catch{$('mitosis-status').textContent='Référence indisponible.';$('dna-status').textContent='Référence indisponible.';}
}
void loadBiology();

/* Two-column numeric table; no eval or execution of imported formulas. */
let dataResult=null,dataRevision=0,dataImportRevision=0;
const dataRows=$('data-rows');
function invalidateData(){
 ++dataRevision;++dataImportRevision;dataResult=null;
 for(const id of ['data-csv','data-report','data-png'])$(id).disabled=true;
 $('data-status').textContent='Données à analyser.';
 const c=$('data-canvas');c.getContext('2d').clearRect(0,0,c.width,c.height);
}
function dataControls(){
 $('data-add').disabled=dataRows.children.length>=200;$('data-remove').disabled=dataRows.children.length<=1;
 Array.from(dataRows.children).forEach((tr,i)=>{tr.firstChild.textContent=String(i+1);tr.querySelectorAll('input').forEach((input,j)=>input.setAttribute('aria-label',(j?'Y':'X')+' ligne '+(i+1)));});
}
function makeDataRow(values){
 const tr=document.createElement('tr'),label=document.createElement('td');tr.append(label);
 for(const value of values){const td=document.createElement('td'),input=document.createElement('input');input.value=value;input.maxLength=80;input.required=true;input.addEventListener('input',invalidateData);td.append(input);tr.append(td);}
 return tr;
}
function fillData(rows){dataRows.replaceChildren(...rows.map(makeDataRow));dataControls();invalidateData();}
const exampleData=()=>[['1','3'],['2','5'],['3','7'],['4','9'],['5','11']];
fillData(exampleData());
$('data-add').addEventListener('click',()=>{if(dataRows.children.length<200){dataRows.append(makeDataRow(['0','0']));dataControls();invalidateData();}});
$('data-remove').addEventListener('click',()=>{if(dataRows.children.length>1){dataRows.lastChild.remove();dataControls();invalidateData();}});
$('data-example').addEventListener('click',()=>{if(window.confirm('Remplacer les données actuelles ?'))fillData(exampleData());});
$('data-import').addEventListener('change',async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 const rev=++dataImportRevision;
 try{if(file.size>65536)throw Error('size');const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
  const r=await request('/workspace/data/csv',{text});if(rev!==dataImportRevision)return;
  if(window.confirm('Remplacer les données par le CSV validé ?'))fillData(r.rows);
 }catch{if(rev===dataImportRevision)$('data-status').textContent='CSV refusé : données actuelles conservées.';}
});
function bounds(values){
 const lo=Math.min(...values),hi=Math.max(...values),pad=lo===hi?Math.max(Math.abs(lo)*.1,1e-6):(hi-lo)*.08;
 return [lo-pad,hi+pad];
}
function drawData(){
 if(!dataResult)return;
 const c=$('data-canvas'),r=dataResult,kind=$('data-chart').value;
 if(kind==='histogram'){
  const bins=r.histogram,first=bins[0],last=bins[bins.length-1],domain=bounds([first.low,last.high]),{g,X,Y}=frame(c,...domain,0,Math.max(...bins.map(b=>b.count))*1.15);
  for(const b of bins){const left=b.low===b.high?domain[0]+(domain[1]-domain[0])*.25:b.low,right=b.low===b.high?domain[1]-(domain[1]-domain[0])*.25:b.high;
   g.fillStyle='#2563eb';g.fillRect(X(left)+1,Y(b.count),Math.max(1,X(right)-X(left)-2),Y(0)-Y(b.count));}
  return;
 }
 const regression=kind==='scatter'?r.regression:null,all=r.points.concat(regression?regression.line:[]),{g,X,Y}=frame(c,...bounds(all.map(p=>p[0])),...bounds(all.map(p=>p[1])));
 function path(points,color){g.strokeStyle=color;g.lineWidth=2.5;g.beginPath();points.forEach(([x,y],i)=>i?g.lineTo(X(x),Y(y)):g.moveTo(X(x),Y(y)));g.stroke();}
 if(kind==='line')path(r.points,'#2563eb');
 if(regression)path(regression.line,'#dc2626');
 for(const [x,y] of r.points){g.fillStyle='#2563eb';g.beginPath();g.arc(X(x),Y(y),4,0,Math.PI*2);g.fill();}
}
function statsText(k,v){
 const f=x=>x===null?'non défini':fmtGeo(x);
 return k+' : moyenne '+f(v.mean)+' · médiane '+f(v.median)+' · variance '+f(v.sample_variance)+' · écart-type '+f(v.sample_sd)+' · uA '+f(v.type_a_standard_uncertainty);
}
$('data-form').addEventListener('submit',async e=>{
 e.preventDefault();invalidateData();const rev=dataRevision,out=$('data-status');
 const rows=Array.from(dataRows.children).map(tr=>Array.from(tr.querySelectorAll('input')).map(i=>i.value));
 try{const r=await request('/workspace/data/analyze',{rows});if(rev!==dataRevision)return;
  dataResult=r;const a=r.regression,reg=a?'Régression Y = '+fmtGeo(a.slope)+' × X + ('+fmtGeo(a.intercept)+') · R² = '+(a.r_squared===null?'non défini':fmtGeo(a.r_squared))+' · r = '+(a.correlation===null?'non défini':fmtGeo(a.correlation)):'Régression non définie (X constant).';
  out.textContent=r.points.length+' observations\\n'+statsText('X',r.x)+'\\n'+statsText('Y',r.y)+'\\n'+reg;
  drawData();for(const id of ['data-csv','data-report','data-png'])$(id).disabled=false;
 }catch{if(rev===dataRevision)out.textContent='Données invalides : vérifie les nombres, formules et limites de précision.';}
});
$('data-chart').addEventListener('change',drawData);
$('data-csv').addEventListener('click',()=>{if(dataResult)assemblyDownload('X,Y\\n'+dataResult.points.map(p=>p.join(',')).join('\\n')+'\\n','donnees-numeriques.csv','text/csv');});
$('data-report').addEventListener('click',()=>{if(dataResult)assemblyDownload(JSON.stringify(dataResult,null,2),'analyse-scientifique.json','application/json');});
$('data-png').addEventListener('click',()=>{if(dataResult)exportCanvas('data-canvas','graphique-scientifique.png');});
let binomialRev=0;
$('binomial-form').addEventListener('submit',async e=>{
 e.preventDefault();const rev=++binomialRev,out=$('binomial-status'),c=$('binomial-canvas');$('binomial-png').disabled=true;c.getContext('2d').clearRect(0,0,c.width,c.height);
 try{const r=await request('/workspace/data/binomial',{trials:Number($('binomial-n').value),probability:$('binomial-p').value});if(rev!==binomialRev)return;
  const {g,X,Y}=frame(c,-.5,r.trials+.5,0,Math.max(...r.points.map(p=>p[1]))*1.12);
  for(const [x,y] of r.points){g.fillStyle='#2563eb';g.fillRect(X(x-.38),Y(y),X(x+.38)-X(x-.38),Y(0)-Y(y));}
  out.textContent='Espérance : '+fmtGeo(r.mean)+' · Variance : '+fmtGeo(r.variance)+' · Somme exacte des probabilités : 1';
  $('binomial-png').disabled=false;
 }catch{if(rev===binomialRev)out.textContent='Paramètres invalides.';}
});
$('binomial-png').addEventListener('click',()=>exportCanvas('binomial-canvas','distribution-binomiale.png'));

const reportKeys=['abstract','method','results','discussion','conclusion'];
let reportResult=null,reportRev=0,reportImportRev=0;
function invalidateReport(){
 ++reportRev;++reportImportRev;reportResult=null;
 for(const id of ['report-md','report-html','report-json'])$(id).disabled=true;
 $('report-preview').replaceChildren();$('report-status').textContent='Brouillon à prévisualiser.';
}
function reportLimits(){
 $('report-equation-add').disabled=$('report-equations').children.length>=12;
 $('report-ref-add').disabled=$('report-references').children.length>=30;
}
function reportRemove(box){
 const b=document.createElement('button');b.type='button';b.textContent='Retirer';
 b.addEventListener('click',()=>{box.remove();reportLimits();invalidateReport();});box.append(b);
}
function addReportEquation(value=''){
 if($('report-equations').children.length>=12)return;
 const box=document.createElement('div'),input=document.createElement('textarea');
 input.maxLength=1000;input.rows=3;input.required=true;input.value=value;input.setAttribute('aria-label','Source LaTeX');box.append(input);reportRemove(box);$('report-equations').append(box);reportLimits();invalidateReport();
}
function addReportReference(value={authors:'',title:'',year:'',doi:''}){
 if($('report-references').children.length>=30)return;
 const box=document.createElement('div');
 for(const [key,label,max] of [['authors','Auteurs',400],['title','Titre de référence',400],['year','Année',200],['doi','DOI',200]]){
  const l=document.createElement('label'),input=document.createElement('input');l.textContent=label;input.dataset.refKey=key;input.maxLength=max;input.value=value[key];input.required=key==='authors'||key==='title';l.append(input);box.append(l);
 }
 reportRemove(box);$('report-references').append(box);reportLimits();invalidateReport();
}
$('report-form').addEventListener('input',invalidateReport);
$('report-equation-add').addEventListener('click',()=>addReportEquation());
$('report-ref-add').addEventListener('click',()=>addReportReference());
function reportDraft(){
 return {title:$('report-title').value,author:$('report-author').value,
  sections:fields('report-',reportKeys),equations:Array.from($('report-equations').querySelectorAll('textarea')).map(n=>n.value),
  references:Array.from($('report-references').children).map(box=>Object.fromEntries(Array.from(box.querySelectorAll('input')).map(n=>[n.dataset.refKey,n.value])))};
}
function showReport(r){
 reportResult=r;const tags={title:'h1',heading:'h2',paragraph:'p',code:'pre'};
 $('report-preview').replaceChildren(...r.blocks.map(b=>{const n=document.createElement(tags[b.type]);n.textContent=b.text;return n;}));
 $('report-status').textContent='Aperçu généré · '+r.draft.references.length+' référence(s) non vérifiée(s).';
 for(const id of ['report-md','report-html','report-json'])$(id).disabled=false;
}
$('report-form').addEventListener('submit',async e=>{
 e.preventDefault();invalidateReport();const rev=reportRev;
 try{const r=await request('/workspace/documents/report',reportDraft());if(rev===reportRev)showReport(r);}
 catch{if(rev===reportRev)$('report-status').textContent='Rapport invalide : vérifier les longueurs, références et DOI.';}
});
$('report-import').addEventListener('change',async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;const rev=++reportImportRev;
 try{
  if(file.size>184320)throw Error('size');
  const draft=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));
  const r=await request('/workspace/documents/report',draft);if(rev!==reportImportRev)return;
  if(!window.confirm('Remplacer le brouillon actuel par le document validé ?'))return;
  const d=r.draft;$('report-title').value=d.title;$('report-author').value=d.author;
  for(const k of reportKeys)$('report-'+k).value=d.sections[k];
  $('report-equations').replaceChildren();$('report-references').replaceChildren();
  d.equations.forEach(addReportEquation);d.references.forEach(addReportReference);
  reportLimits();invalidateReport();showReport(r);
 }catch{if(rev===reportImportRev)$('report-status').textContent='Brouillon refusé : document actuel conservé.';}
});
$('report-md').addEventListener('click',()=>{if(reportResult)assemblyDownload(reportResult.markdown,'rapport-scientifique.md','text/markdown;charset=utf-8');});
$('report-html').addEventListener('click',()=>{if(reportResult)assemblyDownload(reportResult.html,'rapport-scientifique.html','text/html;charset=utf-8');});
$('report-json').addEventListener('click',()=>{if(reportResult)assemblyDownload(JSON.stringify(reportResult.draft,null,2),'brouillon-scientifique.json','application/json');});

const researchConfig={
 sources:{limit:30,fields:[['id','Identifiant',32],['citation','Référence bibliographique',600],['locator','Localisation précise (page, DOI, lien)',600]]},
 evidence:{limit:60,fields:[['source_id','Identifiant de la source',32],['stance','Position',['supports','contradicts','inconclusive']],['observation','Observation',2000],['limitation','Limites et incertitudes',1000]]},
 experiments:{limit:20,fields:[['method','Méthode et conditions',2000],['expected','Résultat attendu',2000],['result','Résultat observé (vide si planifié)',2000],['limitations','Limites et reproductibilité',2000],['replication','État',['planned','reported','independent_reported']]]}
};
const researchLabels={supports:'Soutient',contradicts:'Contredit',inconclusive:'Non concluant',planned:'Planifiée',reported:'Résultat déclaré',independent_reported:'Reproduction indépendante déclarée'};
let researchResult=null,researchRev=0,researchImportRev=0;
function invalidateResearch(){
 ++researchRev;++researchImportRev;researchResult=null;
 $('research-export').disabled=true;$('research-draft').disabled=true;$('research-status').textContent='Dossier à examiner.';
}
function researchControls(){for(const [key,cfg] of Object.entries(researchConfig))$('research-'+key+'-add').disabled=$('research-'+key).children.length>=cfg.limit;}
function addResearchRow(key,value={}){
 const cfg=researchConfig[key],host=$('research-'+key);
 if(host.children.length>=cfg.limit)return;
 const box=document.createElement('fieldset');
 for(const [name,label,kind] of cfg.fields){
  const l=document.createElement('label');l.textContent=label;
  const n=document.createElement(Array.isArray(kind)?'select':kind>=600?'textarea':'input');
  n.dataset.researchKey=name;
  if(Array.isArray(kind)){for(const v of kind){const o=option(v);o.textContent=researchLabels[v];n.append(o);}n.value=value[name]??kind[0];}
  else{n.maxLength=kind;n.value=value[name]??'';n.required=name!=='result';if(kind>=600)n.rows=3;}
  l.append(n);box.append(l);
 }
 const remove=document.createElement('button');remove.type='button';remove.textContent='Retirer';
 remove.addEventListener('click',()=>{box.remove();researchControls();invalidateResearch();});box.append(remove);
 host.append(box);researchControls();invalidateResearch();
}
for(const key of Object.keys(researchConfig))$('research-'+key+'-add').addEventListener('click',()=>addResearchRow(key));
$('research-form').addEventListener('input',invalidateResearch);
$('research-form').addEventListener('change',invalidateResearch);
function researchDraft(){
 const d={hypothesis:$('research-hypothesis').value,prediction:$('research-prediction').value};
 for(const key of Object.keys(researchConfig))d[key]=Array.from($('research-'+key).children).map(box=>Object.fromEntries(Array.from(box.querySelectorAll('[data-research-key]')).map(n=>[n.dataset.researchKey,n.value])));
 return d;
}
function showResearch(r){
 researchResult=r;
 const labels={conflicting_reports:'Observations contradictoires déclarées',counterevidence_reported:'Contre-preuves déclarées',support_reported:'Soutien déclaré',insufficient_evidence:'Preuves insuffisantes'};
 $('research-status').textContent=labels[r.status]+'\\nSoutien : '+r.counts.supports+' · Contradiction : '+r.counts.contradicts+' · Non concluant : '+r.counts.inconclusive+'\\n'+r.warnings.join('\\n')+'\\nSHA-256 : '+r.sha256;
 $('research-export').disabled=false;$('research-draft').disabled=false;
}
$('research-form').addEventListener('submit',async e=>{
 e.preventDefault();invalidateResearch();const rev=researchRev;
 try{const r=await request('/workspace/research/review',researchDraft());if(rev===researchRev)showResearch(r);}
 catch{if(rev===researchRev)$('research-status').textContent='Dossier refusé : vérifier les identifiants de sources, doublons, champs requis et résultats.';}
});
$('research-import').addEventListener('change',async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;const rev=++researchImportRev;
 try{
  if(file.size>524288)throw Error('size');
  const raw=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));
  const r=await request('/workspace/research/review',raw.draft??raw);if(rev!==researchImportRev)return;
  if(!window.confirm('Remplacer le dossier actuel ?'))return;
  $('research-hypothesis').value=r.draft.hypothesis;$('research-prediction').value=r.draft.prediction;
  for(const key of Object.keys(researchConfig)){$('research-'+key).replaceChildren();r.draft[key].forEach(row=>addResearchRow(key,row));}
  researchControls();invalidateResearch();showResearch(r);
 }catch{if(rev===researchImportRev)$('research-status').textContent='Import refusé : dossier actuel conservé.';}
});
$('research-export').addEventListener('click',()=>{if(researchResult)assemblyDownload(JSON.stringify(researchResult,null,2),'dossier-recherche.json','application/json');});
$('research-draft').addEventListener('click',()=>{if(researchResult)assemblyDownload(JSON.stringify(researchResult.draft,null,2),'brouillon-recherche.json','application/json');});

let bibResult=null,bibRevision=0,bibEnabled=false,bibBusy=false;
function invalidateBibliography(){
 ++bibRevision;bibResult=null;$('bib-results').replaceChildren();$('bib-export').disabled=true;
}
async function loadBibliographyStatus(){
 try{const res=await fetch('/workspace/research/bibliography/status',{cache:'no-store'});if(!res.ok)throw Error('status');
  const r=await res.json();bibEnabled=r.enabled===true;
  $('bib-network').textContent=bibEnabled?'Réseau autorisé par l’opérateur. Consentement requis à chaque recherche.':'Réseau désactivé. Démarrer localement avec SP_WORKSPACE_RESEARCH_NETWORK=1 pour autoriser les recherches.';
  $('bib-search').disabled=!bibEnabled;
 }catch{$('bib-network').textContent='Autorisation réseau indisponible.';}
}
void loadBibliographyStatus();
$('bib-query').addEventListener('input',()=>{invalidateBibliography();$('bib-consent').checked=false;$('bib-status').textContent='Nouvelle recherche à autoriser.';});
$('bib-rows').addEventListener('input',()=>{invalidateBibliography();$('bib-consent').checked=false;$('bib-status').textContent='Nouvelle recherche à autoriser.';});
function showBibliography(r){
 bibResult=r;$('bib-status').textContent=r.count+' publication(s) · métadonnées uniquement · non vérifiées scientifiquement.';
 const host=$('bib-results');
 for(const record of r.records){
  const box=document.createElement('article'),title=document.createElement('h3'),info=document.createElement('p'),link=document.createElement('a'),add=document.createElement('button');
  title.textContent=record.title;info.textContent=(record.year??'Année inconnue')+' · '+record.kind+' · DOI '+record.doi;
  link.href='https://doi.org/'+record.doi.split('/').map(encodeURIComponent).join('/');link.textContent='Consulter la publication (site externe)';link.target='_blank';link.rel='noopener noreferrer';
  add.type='button';add.textContent='Ajouter comme source au journal';
  add.addEventListener('click',()=>{
   const fields=$('research-sources').querySelectorAll('[data-research-key=id]'),used=new Set(Array.from(fields,n=>n.value.trim()));
   const existing=Array.from($('research-sources').querySelectorAll('[data-research-key=locator]')).some(n=>n.value===record.source);
   if(existing){$('bib-status').textContent='Cette source est déjà dans le journal.';return;}
   if($('research-sources').children.length>=30){$('bib-status').textContent='Journal plein (30 sources).';return;}
   let i=1;while(used.has('S'+i))i++;
   addResearchRow('sources',{id:'S'+i,citation:record.title+(record.year?' ('+record.year+')':''),locator:record.source});
   $('bib-status').textContent='Source S'+i+' ajoutée au journal, sans validation de son contenu.';add.disabled=true;
  });
  box.append(title,info,link,document.createElement('br'),add);host.append(box);
 }
 $('bib-export').disabled=false;
}
$('bib-form').addEventListener('submit',async e=>{
 e.preventDefault();if(!bibEnabled||bibBusy||!$('bib-consent').checked)return;
 invalidateBibliography();const rev=bibRevision;bibBusy=true;$('bib-search').disabled=true;$('bib-consent').checked=false;
 $('bib-status').textContent='Recherche bibliographique en cours…';
 try{const r=await request('/workspace/research/bibliography',{query:$('bib-query').value,rows:Number($('bib-rows').value),consent:true});if(rev===bibRevision)showBibliography(r);}
 catch{if(rev===bibRevision)$('bib-status').textContent='Recherche refusée ou fournisseur indisponible. Vérifier l’autorisation et réessayer après le délai de protection.';}
 finally{bibBusy=false;$('bib-search').disabled=!bibEnabled;}
});
$('bib-export').addEventListener('click',()=>{if(bibResult)assemblyDownload(JSON.stringify(bibResult,null,2),'publications-crossref.json','application/json');});

$('energy-mode').addEventListener('change',updateEnergy);
if(typeof energyPreference.addEventListener==='function')energyPreference.addEventListener('change',()=>{if($('energy-mode').value==='auto')updateEnergy();});
updateEnergy();

let resourceRevision=0,backupBusy=false;
async function refreshResources(){
 const rev=++resourceRevision,mode=effectiveEnergyMode(),out=$('resource-status');
 out.textContent='Diagnostic en cours…';
 try{
  const res=await fetch('/workspace/resources?mode='+encodeURIComponent(mode),{cache:'no-store'});
  if(!res.ok)throw Error('probe');
  const r=await res.json();if(rev!==resourceRevision)return;
  const h=r.hardware,p=r.policy;
  const memory=v=>v===null?'inconnue':(v/1048576).toFixed(0)+' Mio';
  out.textContent=h.system+' · '+h.architecture+' · '+h.usable_cpus+' CPU utilisables sur '+h.logical_cpus+
    ' · RAM disponible : '+memory(h.available_ram_bytes)+' · Profil conseillé : '+p.profile+
    ' · Travailleurs conseillés : '+p.cpu_workers_cap+' · Budget RAM conseillé : '+memory(p.suggested_memory_budget_bytes)+
    ' · GPU et calcul distant non activés. Recommandations uniquement.';
 }catch{if(rev===resourceRevision)out.textContent='Diagnostic indisponible.';}
}
async function refreshOffline(){
 try{
  const res=await fetch('/workspace/offline/status',{cache:'no-store'});if(!res.ok)throw Error('status');
  const r=await res.json();
  $('offline-status').textContent=(r.offline_mode?'Mode hors ligne actif.':'Mode hors ligne non activé par l’opérateur.')+
    ' Recherche bibliographique : '+(r.bibliography_enabled?'autorisée avec consentement':'désactivée')+
    '. Le serveur local reste nécessaire.';
 }catch{$('offline-status').textContent='État hors ligne indisponible.';}
}
function setBackupBusy(value){
 backupBusy=value;$('backup-export').disabled=value;$('backup-import').disabled=value;
}
$('backup-export').addEventListener('click',async()=>{
 if(backupBusy)return;
 const out=$('backup-status'),data={};
 if($('backup-document').checked)data.document=reportDraft();
 if($('backup-research').checked)data.research=researchDraft();
 if(!Object.keys(data).length){out.textContent='Sélectionner au moins un brouillon.';return;}
 setBackupBusy(true);
 try{
  const res=await fetch('/workspace/offline/export',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data}),cache:'no-store'});
  if(!res.ok)throw Error('export');
  const encoded=await res.text();
  assemblyDownload(encoded,'workspace-backup.json','application/json');
  out.textContent='Sauvegarde vérifiée et téléchargement demandé.';
 }catch{out.textContent='Sauvegarde refusée : vérifier les brouillons sélectionnés.';}
 finally{setBackupBusy(false);}
});
$('backup-import').addEventListener('change',async e=>{
 const file=e.target.files[0];e.target.value='';if(!file||backupBusy)return;
 const out=$('backup-status'),reportStart=++reportImportRev,researchStart=++researchImportRev;
 setBackupBusy(true);
 try{
  if(file.size>600000)throw Error('size');
  const snapshot=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
  const result=await request('/workspace/offline/restore',{snapshot});
  const data=result.data;
  if(reportStart!==reportImportRev||researchStart!==researchImportRev){out.textContent='Brouillon modifié pendant la lecture : import annulé.';return;}
  if(!window.confirm('Remplacer les brouillons concernés par la sauvegarde vérifiée ?')){out.textContent='Restauration annulée.';return;}
  if(data.document){
   const d=data.document;$('report-title').value=d.title;$('report-author').value=d.author;
   for(const k of reportKeys)$('report-'+k).value=d.sections[k];
   $('report-equations').replaceChildren();$('report-references').replaceChildren();
   d.equations.forEach(addReportEquation);d.references.forEach(addReportReference);
   reportLimits();invalidateReport();
  }
  if(data.research){
   const d=data.research;$('research-hypothesis').value=d.hypothesis;$('research-prediction').value=d.prediction;
   for(const key of Object.keys(researchConfig)){$('research-'+key).replaceChildren();d[key].forEach(row=>addResearchRow(key,row));}
   researchControls();invalidateResearch();
  }
  out.textContent='Brouillons restaurés. Prévisualiser ou examiner avant utilisation. Intégrité vérifiée, auteur non authentifié.';
 }catch{out.textContent='Sauvegarde refusée : vérifier le fichier et son intégrité.';}
 finally{setBackupBusy(false);}
});
$('resource-refresh').addEventListener('click',refreshResources);
$('energy-mode').addEventListener('change',refreshResources);
if(typeof energyPreference.addEventListener==='function')energyPreference.addEventListener('change',()=>{if($('energy-mode').value==='auto')refreshResources();});
void refreshOffline();void refreshResources();

let computeBusy=false;
function computeControls(busy){
 computeBusy=busy;$('compute-submit').disabled=busy;$('compute-task').disabled=busy;
 for(const id of ['compute-refresh','compute-cancel'])$(id).disabled=busy||!$('compute-task').value;
}
function displayCompute(r){
 const labels={queued:'En attente',running:'En cours',completed:'Terminé',failed:'Échec',cancelled:'Annulé'};
 $('compute-status').textContent=(labels[r.status]??'État inconnu')+' · '+r.kind+
 (r.result===null?'':'\\n'+JSON.stringify(r.result,null,2));
}
async function computeRequest(method,id,body){
 const url='/workspace/compute/tasks'+(id?'/'+encodeURIComponent(id):'');
 const options={method,cache:'no-store'};
 if(body){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
 const res=await fetch(url,options);
 if(!res.ok)throw Error('task refused');
 return res.json();
}
$('compute-submit').addEventListener('click',async()=>{
 if(computeBusy)return;
 const kind=$('compute-kind').value,body={kind};
 if(kind==='sum'||kind==='sum_squares'){
  const parts=$('compute-values').value.split(',').map(s=>s.trim());
  if(parts.length>256||parts.some(s=>!/^[-+]?[0-9]{1,10}$/.test(s)||Math.abs(Number(s))>1000000000)){
   $('compute-status').textContent='Entiers invalides ou trop nombreux.';return;
  }
  body.values=parts.map(Number);
 }else if(kind==='benchmark'){
  body.iterations=Number($('compute-iterations').value);
  if(!Number.isInteger(body.iterations)||body.iterations<1||body.iterations>30){$('compute-status').textContent='Itérations : 1 à 30.';return;}
 }
 computeControls(true);
 try{
  const r=await computeRequest('POST',null,body);
  const select=$('compute-task'),entry=option(r.id);
  entry.textContent=r.kind+' · '+r.id.slice(0,8);select.append(entry);
  if(select.options.length>25)select.remove(1);
  select.value=r.id;displayCompute(r);
 }catch{$('compute-status').textContent='Tâche refusée ou file pleine.';}
 finally{computeControls(false);}
});
async function inspectCompute(method='GET'){
 const id=$('compute-task').value;if(!id||computeBusy)return;
 computeControls(true);
 try{displayCompute(await computeRequest(method,id));}
 catch{$('compute-status').textContent=method==='DELETE'?'Annulation impossible : la tâche n’est peut-être plus en attente.':'Tâche indisponible ou expirée.';}
 finally{computeControls(false);}
}
$('compute-refresh').addEventListener('click',()=>inspectCompute());
$('compute-cancel').addEventListener('click',()=>inspectCompute('DELETE'));
$('compute-task').addEventListener('change',()=>{computeControls(false);if($('compute-task').value)void inspectCompute();else $('compute-status').textContent='';});
"""
