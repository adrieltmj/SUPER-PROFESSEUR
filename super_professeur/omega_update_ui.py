"""Update and recovery information; offline trust remains operator controlled."""
HTML="""<section id="professional-update"><p class="eyebrow">AEGIS · MISES À JOUR</p><h1>Versions et sauvegardes</h1><p id="update-installed" role="status">Version du moteur à vérifier.</p><button id="update-refresh" disabled>Afficher la version installée</button><h2>Contrôle d'une nouvelle version</h2><p>Aucune vérification automatique sur Internet. Les candidats ne sont pas des publications certifiées. Un opérateur doit disposer de la clé publique Ed25519 de confiance obtenue indépendamment, du manifeste signé et du fichier de distribution.</p><pre>python -m super_professeur.omega_update manifeste.json signature.bin cle-publique.bin paquet.zip --installed VERSION --platform linux</pre><p>Adapte la plateforme et la version. Vérifier le fichier puis utiliser l'installateur approprié ; aucune installation silencieuse.</p><h2>Sauvegarde et restauration sur ordinateur</h2><p>Arrête le moteur avant de changer la base active. Utilise une clé aléatoire de 32 octets conservée séparément. La restauration se fait dans un nouveau fichier et révoque les sessions ; elle ne remplace jamais automatiquement la base active.</p><pre>python -m super_professeur.aegis_encrypted_backup encrypt BASE SAUVEGARDE
python -m super_professeur.aegis_encrypted_backup restore SAUVEGARDE NOUVELLE_BASE</pre><p>Les outils cryptographiques nécessitent les dépendances de sauvegarde. La restauration est une opération locale d'administration, pas un accès à la base depuis le navigateur.</p></section>"""
def decorate(html):
    html=html.replace('<button type="button" data-screen="system">Ressources et IA</button>','<button type="button" data-screen="system">Ressources et IA</button><button type="button" data-screen="update">Mises à jour</button>')
    return html.replace('<section id="studio-instruments">',HTML+'<section id="studio-instruments">')
SCRIPT=r"""
const updateControls=controls;
controls=function(){updateControls();el('update-refresh').disabled=busy||!token;};
const updateSession=session;
session=function(t){updateSession(t);el('update-installed').textContent='Version du moteur à vérifier.';};
el('update-refresh').onclick=()=>learningWork('update-installed',async()=>{
 const data=await localRead('/v3/omega/system/status');
 el('update-installed').textContent='Version du moteur : '+data.version+' · aucune recherche de mise à jour effectuée.';
});
controls();
"""
