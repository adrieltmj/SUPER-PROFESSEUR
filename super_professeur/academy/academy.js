"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const pages = {home:"Vue d'ensemble",tutor:"Professeur",dialogue:"Dialogue",library:"Bibliothèque",lessons:"Apprentissage",research:"Recherche",lab:"Laboratoire",progress:"Mon parcours"};
  let token = null, username = null, activeLesson = null, hintIndex = 0, hintCount = 0, lessonRequest = 0, loggingOut = false;
  const notice = message => { $("notice").textContent = message || ""; $("notice").hidden = !message; };
  function element(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=String(text); if(cls)n.className=cls; return n; }
  function clearSession() { token=null; username=null; lessonRequest++; activeLesson=null; $("lesson-detail").hidden=true; $("answer").value=""; $("lesson-feedback").replaceChildren(); for(const id of ["topic","query","research-topic","reason-question","username","password"])$(id).value=""; $("domain").value=""; resetDialogue(); resetMap(); resetLab(); resetResearchPractice(); $("reason-result").replaceChildren(); token=null; username=null; $("account").textContent="Se connecter"; $("progress-result").replaceChildren(); $("tutor-result").replaceChildren(); $("library-result").replaceChildren(); $("research-result").replaceChildren(); }
  async function api(path,{method="GET",body,auth=false}={}) {
    if(auth && !token) throw new Error("Connectez-vous pour accéder à cet espace.");
    if(loggingOut && path!=="/auth/logout" && !(method==="DELETE" && path.startsWith("/v1/sapiens/contexts/")))throw new Error("Déconnexion en cours.");
    const headers={Accept:"application/json"};
    const usedToken=token;
    if(auth)headers.Authorization="Bearer "+usedToken;
    if(body!==undefined)headers["Content-Type"]="application/json";
    const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),25000);
    try {
    const response=await fetch(path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),credentials:"omit",cache:"no-store",redirect:"error",signal:controller.signal});
    if(response.status===401 && auth){if(token===usedToken)clearSession();throw new Error("Session expirée. Veuillez vous reconnecter.");}
    if(!response.ok){const messages={401:"Identifiants incorrects.",409:"Impossible de créer ce compte.",422:"Données invalides. Vérifiez les champs.",429:"Trop de tentatives. Réessayez plus tard.",503:"Service indisponible."};throw new Error(messages[response.status]||"Impossible de terminer la demande ("+response.status+").");}
    const data=await response.json();
    if(auth && token!==usedToken)throw new Error("Session modifiée. Réessayez.");
    return data;
    }catch(err){if(err.name==="AbortError")throw new Error("Délai de réponse dépassé. Le serveur peut avoir reçu la demande.");throw err;}finally{clearTimeout(timeout);}
  }
  function navigate(page, updateHistory=true) {
    if(!Object.hasOwn(pages,page))return;
    if(page!=="dialogue")stopVoice();
    if(updateHistory && location.hash!=="#"+page)history.pushState(null,"","#"+page);
    setMenu(false);
    document.querySelectorAll("[data-view]").forEach(n=>n.hidden=n.dataset.view!==page);
    document.querySelectorAll("[data-page]").forEach(n=>{if(n.dataset.page===page)n.setAttribute("aria-current","page");else n.removeAttribute("aria-current");});
    $("page-title").textContent=pages[page]; notice(""); $("main").focus({preventScroll:true});window.scrollTo(0,0);
    if(page==="lessons")loadLessons();
    if(page==="lab" && token)loadProtocols();
    if(page==="library" && token)loadMap();
    if(page==="progress" && token)loadProgress();
  }
  function setMenu(open){$("nav-toggle").setAttribute("aria-expanded",String(open));$("main-nav").classList.toggle("is-open",open);}
  $("nav-toggle").addEventListener("click",()=>setMenu($("nav-toggle").getAttribute("aria-expanded")!=="true"));
  document.addEventListener("keydown",e=>{if(e.key==="Escape" && $("nav-toggle").getAttribute("aria-expanded")==="true"){setMenu(false);$("nav-toggle").focus();}});
  window.addEventListener("hashchange",()=>navigate(Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):"home",false));
  document.querySelectorAll("[data-page]").forEach(n=>n.addEventListener("click",()=>navigate(n.dataset.page)));
  document.querySelectorAll("[data-go]").forEach(n=>n.addEventListener("click",()=>navigate(n.dataset.go)));
  document.querySelectorAll("[data-topic]").forEach(n=>n.addEventListener("click",()=>{navigate("tutor");$("topic").value=n.dataset.topic;$("domain").value=n.dataset.domain;$("topic").focus();}));
  function requireSession(){if(loggingOut){notice("Déconnexion en cours.");return false;}if(token)return true;$("auth-message").textContent="Connectez-vous pour continuer.";$("auth-dialog").showModal();return false;}
  function busy(form,value){form.querySelectorAll("button").forEach(b=>b.disabled=value);form.setAttribute("aria-busy",String(value));}
  function renderReferences(parent,refs) {
    if(!Array.isArray(refs)||!refs.length)return;
    parent.append(element("h3","Références et provenance"));
    for(const ref of refs){
      const item=element("div",undefined,"reference"); item.append(element("strong",ref.title||ref.id||"Référence"));
      if(ref.body)item.append(element("p",ref.body));
      try{const url=new URL(ref.source);if(url.protocol==="https:"&&!url.username&&!url.password){const link=element("a",url.hostname);link.href=url.href;link.target="_blank";link.rel="noopener noreferrer";const line=element("p");line.append(link);item.append(line);}}catch{}
      item.append(element("small","Statut : "+(ref.status||"non précisé")+" · Version : "+(ref.revision||"non précisée")));
      if(ref.sha256)item.append(element("small","SHA-256 : "+ref.sha256));
      parent.append(item);
    }
  }
  function showResult(target,title,text){target.replaceChildren();const card=element("article");card.append(element("h2",title));if(text)card.append(element("p",text));target.append(card);return card;}
  async function submit(form,callback){if(!requireSession())return;busy(form,true);notice("");try{await callback();}catch(e){notice(e.message);}finally{busy(form,false);}}
  $("account").addEventListener("click",async()=>{
    if(loggingOut)return;
    if(!token){$("auth-message").textContent="";$("auth-dialog").showModal();return;}
    // Do not race a context creation; let the bounded request finish first.
    if(dialoguePending){notice("Un échange est en cours. Réessayez après sa réponse ou son délai maximal.");return;}
    loggingOut=true;$("account").disabled=true;stopVoice();
    try{const contextRemoved=await closeDialogueContext();await api("/auth/logout",{method:"POST",auth:true});clearSession();notice(contextRemoved?"Vous êtes déconnecté.":"Déconnecté ; suppression du contexte serveur non confirmée.");}
    catch(e){clearSession();notice("Session locale effacée ; déconnexion serveur non confirmée.");}
    finally{loggingOut=false;$("account").disabled=false;}
  });
  $("close-dialog").addEventListener("click",()=>$("auth-dialog").close());
  $("auth-dialog").addEventListener("close",()=>{$("password").value="";});
  $("auth-form").addEventListener("submit",async e=>{
    e.preventDefault();const form=e.currentTarget, mode=e.submitter?.value||"login";
    const body={username:$("username").value.trim(),password:$("password").value};
    busy(form,true);$("auth-message").textContent="";
    try{if(mode==="register"){await api("/auth/register",{method:"POST",body});$("auth-message").textContent="Compte créé. Connectez-vous maintenant.";return;}
      const data=await api("/auth/login",{method:"POST",body});token=data.access_token;username=body.username;$("account").textContent=username+" · Déconnexion";$("auth-dialog").close();notice("Connexion réussie. Vous pouvez soumettre votre question.");if(!$("protocol").closest("[data-view]").hidden)loadProtocols();if(!$("map-domain").closest("[data-view]").hidden)loadMap();if(!$("refresh-progress").closest("[data-view]").hidden)loadProgress();
    }catch(err){$("auth-message").textContent=err.message;}finally{$("password").value="";busy(form,false);}
  });
  $("tutor-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{
    const topic=$("topic").value.trim();const domain=$("domain").value;const target=$("tutor-result");
    target.replaceChildren(element("p","Recherche dans le corpus…"));
    try{const data=await api("/v1/tutor",{method:"POST",auth:true,body:{topic,domain:domain||null}});
      const card=showResult(target,data.status==="curated_reference"?"Explication documentée":"Références insuffisantes",data.message);
      if(data.status==="curated_reference"){card.prepend(element("span","Référence éditoriale · non indépendante","tag"));for(const explanation of data.explanations||[])card.append(element("p",explanation.text+" ["+explanation.citation+"]"));renderReferences(card,data.references);if(data.activity)card.append(element("h3","À vous de pratiquer"),element("p",data.activity));if(data.limitations)card.append(element("p",data.limitations));}
    }catch(err){target.replaceChildren();throw err;}
  });});
  $("library-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{
    const target=$("library-result");target.replaceChildren(element("p","Recherche…"));
    try{const data=await api("/v1/knowledge/search?q="+encodeURIComponent($("query").value.trim()),{auth:true});
      const card=showResult(target,"Résultats du corpus",data.results.length?"Documents disponibles dans la bibliothèque locale.":"Aucun document correspondant.");renderReferences(card,data.results);
    }catch(err){target.replaceChildren();throw err;}
  });});
  $("research-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{
    const target=$("research-result");target.replaceChildren(element("p","Construction du plan…"));
    try{const data=await api("/v1/research/plan",{method:"POST",auth:true,body:{topic:$("research-topic").value.trim()}});
      const card=showResult(target,"Plan de recherche",data.topic);card.prepend(element("span","Méthode proposée · découverte non validée","tag"));const list=element("ol");for(const step of data.steps||[])list.append(element("li",step));card.append(list);renderReferences(card,data.references);
    }catch(err){target.replaceChildren();throw err;}
  });});
  async function loadLessons(){
    const target=$("lesson-list");try{const list=await api("/lessons");target.replaceChildren();for(const item of list){const button=element("button",item.title);button.type="button";button.addEventListener("click",()=>loadLesson(item.id));target.append(button);}}catch(e){notice(e.message);}
  }
  async function loadLesson(id){const sequence=++lessonRequest;try{const lesson=await api("/lessons/"+encodeURIComponent(id));if(sequence!==lessonRequest)return;activeLesson=id;hintIndex=0;hintCount=lesson.hints_available;$("lesson-title").textContent=lesson.title;$("lesson-explanation").textContent=lesson.explanation;$("lesson-question").textContent=lesson.question;$("lesson-feedback").replaceChildren();$("answer").value="";$("hint").disabled=!hintCount;$("lesson-detail").hidden=false;}catch(e){notice(e.message);}}
  $("answer-form").addEventListener("submit",async e=>{
    e.preventDefault();if(!activeLesson)return;const id=activeLesson, form=e.currentTarget, signed=!!token;busy(form,true);try{const data=await api((signed?"/me/lessons/":"/lessons/")+encodeURIComponent(id)+"/attempts",{method:"POST",body:{response:$("answer").value},auth:signed});if(id!==activeLesson)return;$("lesson-feedback").replaceChildren(element("strong",data.correct?"Réponse correcte":"À revoir"),element("p",data.feedback),element("p",signed?"Tentative enregistrée. Maîtrise non vérifiée.":"Mode démonstration, tentative non enregistrée."));}catch(err){notice(err.message);}finally{busy(form,false);$("hint").disabled=hintIndex>=hintCount;}
  });
  $("hint").addEventListener("click",async()=>{if(!activeLesson||hintIndex>=hintCount)return;const id=activeLesson;const next=hintIndex+1;$("hint").disabled=true;try{const data=await api("/lessons/"+encodeURIComponent(id)+"/hints/"+next);if(id!==activeLesson)return;hintIndex=next;$("lesson-feedback").replaceChildren(element("p",data.hint));}catch(e){notice(e.message);}finally{$("hint").disabled=hintIndex>=hintCount;}});
  async function loadProgress(){if(!requireSession())return;try{const data=await api("/me/progress",{auth:true});const target=$("progress-result");const card=showResult(target,"Tentatives enregistrées","Maîtrise non vérifiée.");const lessons=data.lessons||[];if(!lessons.length)card.append(element("p","Aucune tentative enregistrée."));else for(const lesson of lessons){const item=element("div",undefined,"reference");for(const [key,value] of Object.entries(lesson)){const labels={lesson_id:"Leçon",attempts:"Tentatives",correct:"Réussites",total:"Total",last_attempt:"Dernière tentative"};item.append(element("p",(labels[key]||key)+" : "+String(value)));}card.append(item);}}catch(e){notice(e.message);}}
  $("refresh-progress").addEventListener("click",loadProgress);

  const models={
    "constant-acceleration-v1":{title:"Mouvement à accélération constante",formula:"x = v₀t + ½at² ; v = v₀ + at",fields:{velocity:["Vitesse initiale (m/s)","0"],acceleration:["Accélération (m/s²)","2"],seconds:["Durée (s)","5"]}},
    "kinetic-energy-v1":{title:"Énergie cinétique",formula:"E = ½mv²",fields:{mass:["Masse (kg)","2"],velocity:["Vitesse (m/s)","3"]}},
    "ohm-law-v1":{title:"Loi d’Ohm",formula:"U = RI ; P = RI²",fields:{current:["Courant (A)","2"],resistance:["Résistance (Ω)","5"]}},
    "pendulum-small-angle-squared-v1":{title:"Pendule simple (petits angles)",formula:"T² / (4π²) = L / g",fields:{length:["Longueur (m)","1"],gravity:["Pesanteur (m/s²)","9.81"]}}
  };
  const resultNames={displacement_m:"Déplacement (m)",final_velocity_m_s:"Vitesse finale (m/s)",energy_J:"Énergie (J)",voltage_V:"Tension (V)",power_W:"Puissance (W)",period_squared_over_4pi_squared_s2:"Période² / (4π²) (s²)"};
  // Localized display only: keep the exact server payload and checksum unchanged.
  const assumptionTranslations={
    "One-dimensional constant acceleration in classical mechanics.":"Accélération constante sur un axe, en mécanique classique.",
    "Classical point mass; nonrelativistic velocity.":"Masse ponctuelle en mécanique classique ; vitesse non relativiste.",
    "Ideal linear resistor, steady state; mathematical model only.":"Résistance linéaire idéale, en régime permanent ; modèle mathématique uniquement.",
    "Ideal simple pendulum, small-angle approximation; normalized period squared.":"Pendule simple idéal, approximation des petits angles ; carré de la période normalisé."
  };
  let lastExperiment=null, labEpoch=0;
  function resetLab(){labEpoch++;lastExperiment=null;$("protocol").replaceChildren();renderInputs();$("lab-result").replaceChildren(element("p","Les résultats apparaîtront après le calcul."));$("lab-reproduction").replaceChildren();$("lab-reproduce").disabled=true;$("link-experiment").checked=false;$("link-experiment").disabled=true;$("hypotheses").replaceChildren();$("hypothesis-status").textContent="";$("hypothesis-question").value="";$("hypothesis-method").value="";}
  async function loadProtocols(){try{const data=await api("/v1/science/protocols",{auth:true});const select=$("protocol");select.replaceChildren();for(const [key,fields] of Object.entries(data.protocols||{})){if(!Object.hasOwn(models,key)||!Array.isArray(fields)||fields.length!==Object.keys(models[key].fields).length||!fields.every(f=>Object.hasOwn(models[key].fields,f)))continue;const option=element("option",models[key].title);option.value=key;select.append(option);}renderInputs();}catch(e){notice(e.message);}}
  function renderInputs(){const key=$("protocol").value;const model=Object.hasOwn(models,key)?models[key]:null;const target=$("lab-inputs");target.replaceChildren();$("lab-formula").textContent=model?model.formula:"Aucun protocole chargé. Connectez-vous.";if(!model){renderChart();return;}for(const [name,[label,example]] of Object.entries(model.fields)){const id="lab-"+name;const l=element("label",label);l.htmlFor=id;const input=element("input");input.id=id;input.name=name;input.value=example;input.maxLength=64;input.required=true;input.inputMode="decimal";target.append(l,input);}renderChart();}

  const svgNS="http://www.w3.org/2000/svg";
  function svgNode(tag,attrs,text){const n=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));if(text!==undefined)n.textContent=text;return n;}
  function fmt(n){return new Intl.NumberFormat("fr-FR",{maximumSignificantDigits:5,notation:(Math.abs(n)>=1e6||(n!==0&&Math.abs(n)<0.001))?"scientific":"standard"}).format(n);}
  function renderChart(){
    const target=$("lab-chart"),summary=$("chart-summary"),table=$("chart-data");target.replaceChildren();summary.textContent="";table.hidden=true;$("chart-rows").replaceChildren();
    const protocol=$("protocol").value;
    if(!Object.hasOwn(models,protocol)){target.append(element("p","Choisissez un protocole pour afficher sa courbe."));return;}
    const inputs={};for(const key of Object.keys(models[protocol].fields)){const input=$("lab-"+key);if(!input)return;inputs[key]=input.value;}
    const data=globalThis.AcademyCharts.series(protocol,inputs);
    if(!data){target.append(element("p","Paramètres invalides ou hors des limites de visualisation."));return;}
    const graph=svgNode("svg",{viewBox:"0 0 640 300",class:"scientific-chart",role:"img","aria-label":data.y+" en fonction de "+data.x});
    const L=92,R=615,T=22,B=244;
    const px=x=>L+(x-data.from)/(data.to-data.from)*(R-L);
    const py=y=>B-(y-data.minY)/(data.maxY-data.minY)*(B-T);
    for(let i=0;i<=4;i++){
      const v=data.minY+(data.maxY-data.minY)*i/4,yy=py(v);
      graph.append(svgNode("line",{x1:L,x2:R,y1:yy,y2:yy,class:"gridline"}),svgNode("text",{x:L-10,y:yy+4,"text-anchor":"end"},fmt(v)));
      const x=data.from+(data.to-data.from)*i/4,xx=px(x);
      graph.append(svgNode("line",{x1:xx,x2:xx,y1:T,y2:B,class:"gridline"}),svgNode("text",{x:xx,y:B+18,"text-anchor":"middle"},fmt(x)));
    }
    graph.append(svgNode("line",{x1:L,x2:R,y1:py(0),y2:py(0),class:"axis"}),svgNode("line",{x1:px(0),x2:px(0),y1:T,y2:B,class:"axis"}));
    graph.append(svgNode("text",{x:L,y:12},data.y),svgNode("text",{x:R,y:290,"text-anchor":"end"},data.x));
    graph.append(svgNode("path",{d:data.points.map((p,i)=>(i?"L":"M")+px(p.x)+" "+py(p.y)).join(" "),class:"curve"}));
    graph.append(svgNode("line",{x1:px(data.marker.x),x2:px(data.marker.x),y1:py(0),y2:py(data.marker.y),class:"marker-line"}),svgNode("circle",{cx:px(data.marker.x),cy:py(data.marker.y),r:5,class:"marker"}));
    target.append(graph);summary.textContent=data.x+" : "+fmt(data.marker.x)+" · "+data.y+" : "+fmt(data.marker.y)+" (prévisualisation)";
    $("chart-x").textContent=data.x;$("chart-y").textContent=data.y;
    for(const p of data.points.filter((_,i)=>i%10===0)){const row=element("tr");row.append(element("td",fmt(p.x)),element("td",fmt(p.y)));$("chart-rows").append(row);}
    table.hidden=false;
  }
  $("lab-inputs").addEventListener("input",renderChart);

  $("protocol").addEventListener("change",renderInputs);
  $("lab-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{
    const protocol=$("protocol").value;if(!Object.hasOwn(models,protocol)){await loadProtocols();return;}
    const inputs={};for(const key of Object.keys(models[protocol].fields))inputs[key]=$("lab-"+key).value.trim().replace(",",".");
    const epoch=++labEpoch;lastExperiment=null;$("lab-reproduce").disabled=true;$("link-experiment").checked=false;$("link-experiment").disabled=true;$("lab-reproduction").replaceChildren();
    $("lab-result").replaceChildren(element("p","Calcul en cours…"));
    try{const data=await api("/v1/science/experiments",{method:"POST",auth:true,body:{protocol,inputs}});if(epoch!==labEpoch)return;
      const target=$("lab-result");target.replaceChildren(element("span","Calcul de modèle · non validé physiquement","tag"));
      for(const [name,value] of Object.entries(data.results||{})){const metric=element("div",undefined,"metric");metric.append(element("small",resultNames[name]||name),element("strong",value));target.append(metric);}
      const saved=element("div",undefined,"saved-inputs");
      saved.append(element("h3","Paramètres enregistrés"),element("p",models[protocol].title));
      const values=element("dl");
      for(const [key,value] of Object.entries(data.inputs||{})){
        const definition=models[protocol].fields[key];
        values.append(element("dt",definition?definition[0]:key),element("dd",value));
      }
      saved.append(values);target.append(saved);
      const assumption=Object.hasOwn(assumptionTranslations,data.assumptions)?assumptionTranslations[data.assumptions]:data.assumptions;
      target.append(element("h3","Hypothèses du modèle"),element("p",assumption),element("p","Empreinte SHA-256 : "+data.sha256,"checksum"));
      lastExperiment=data.id;$("lab-reproduce").disabled=false;$("link-experiment").disabled=false;
    }catch(err){if(epoch===labEpoch)$("lab-result").replaceChildren(element("p","Calcul non disponible."));throw err;}
  });});
  $("lab-reproduce").addEventListener("click",async()=>{if(!lastExperiment)return;const id=lastExperiment,epoch=labEpoch;$("lab-reproduce").disabled=true;try{const data=await api("/v1/science/experiments/"+encodeURIComponent(id)+"/reproduce",{method:"POST",auth:true});if(epoch!==labEpoch)return;$("lab-reproduction").replaceChildren(element("strong",data.matches?"Résultat reproduit à l'identique":"Divergence détectée"),element("p","Même implémentation. Ce contrôle n’est pas une vérification indépendante."));}catch(e){notice(e.message);}finally{if(epoch===labEpoch)$("lab-reproduce").disabled=false;}});
  async function loadHypotheses(){if(!requireSession())return;try{const data=await api("/v1/science/proposals",{auth:true});const target=$("hypotheses");target.replaceChildren();if(!data.results.length)target.append(element("p","Aucune hypothèse enregistrée."));for(const item of data.results){const card=element("article");card.append(element("span","Hypothèse non validée","tag"),element("h3",item.question),element("p",item.method),element("p",item.experiment_id?"Calcul associé":"Sans calcul associé"));target.append(card);}}catch(e){notice(e.message);}}
  $("load-hypotheses").addEventListener("click",loadHypotheses);
  $("hypothesis-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{const body={question:$("hypothesis-question").value.trim(),method:$("hypothesis-method").value.trim(),experiment_id:$("link-experiment").checked?lastExperiment:null};await api("/v1/science/proposals",{method:"POST",auth:true,body});$("hypothesis-status").textContent="Hypothèse enregistrée, sans validation scientifique.";$("hypothesis-question").value="";$("hypothesis-method").value="";await loadHypotheses();});});
  $("reason-form").addEventListener("submit",e=>{e.preventDefault();submit(e.currentTarget,async()=>{
    const target=$("reason-result");target.replaceChildren(element("p","Analyse du problème…"));try{
      const data=await api("/v1/sapiens/ask",{method:"POST",auth:true,body:{question:$("reason-question").value.trim()}});
      const card=showResult(target,data.status==="solved"?"Résultat du modèle":"Question non résolue",data.status==="solved"?undefined:data.reason||"Le moteur ne peut pas conclure.");
      if(data.status==="solved"){card.prepend(element("span","Périmètre mathématique ou logique contrôlé","tag"));card.append(element("p",typeof data.answer==="object"?JSON.stringify(data.answer):String(data.answer)),element("p",data.independent_computational_checks?"Contrôles de calcul réussis. Pas de certification générale.":"Contrôles incomplets."));}
      if(Array.isArray(data.trace)){card.append(element("h3","Étapes et vérifications"));for(const step of data.trace){const row=element("div",undefined,"trace");row.append(element("strong",String(step.id||"Étape")),element("pre",JSON.stringify(step,null,2)));card.append(row);}}
    }catch(err){target.replaceChildren();throw err;}
  });});


  let mapEpoch=0,detailEpoch=0,mapOffset=0,mapNext=null;
  function resetMap(){mapEpoch++;detailEpoch++;mapOffset=0;mapNext=null;$("map-prev").disabled=true;$("map-next").disabled=true;$("knowledge-map").replaceChildren();$("map-visual").replaceChildren();$("map-detail").replaceChildren();$("map-summary").textContent="";$("map-domain").replaceChildren(new Option("Toutes les disciplines",""));}
  function drawMap(data){
    const visual=$("map-visual");visual.replaceChildren();
    // Larger corpora use the equally accessible grouped list rather than crowded graphics.
    if(!data.nodes.length||data.nodes.length>20)return;
    const groups=new Map();for(const n of data.nodes){if(!groups.has(n.domain))groups.set(n.domain,[]);groups.get(n.domain).push(n);}
    const domains=[...groups.keys()];if(domains.length>4)return;
    const width=700, col=width/domains.length, rows=Math.max(...[...groups.values()].map(x=>x.length)),height=70+rows*57;
    const graph=svgNode("svg",{viewBox:"0 0 "+width+" "+height,class:"map-canvas",role:"img","aria-label":"Carte des suggestions de parcours entre "+data.nodes.length+" concepts. La liste suivante permet de consulter chaque concept."});
    const pos=new Map();
    domains.forEach((domain,i)=>{const x=i*col;graph.append(svgNode("rect",{x:x+5,y:8,width:col-10,height:height-16,rx:8,class:"domain-box"}),svgNode("text",{x:x+col/2,y:30,"text-anchor":"middle",class:"domain-title"},domain));groups.get(domain).forEach((n,j)=>pos.set(n.id,{x:x+col/2,y:65+j*57,node:n}));});
    for(const edge of data.edges){const p=pos.get(edge.source),q=pos.get(edge.target);if(!p||!q)continue;const line=svgNode("line",{x1:p.x,y1:p.y,x2:q.x,y2:q.y,class:"connection"});line.append(svgNode("title",{},edge.label));graph.append(line);}
    for(const p of pos.values()){const title=p.node.title, max=Math.max(12,Math.floor((col-23)/6.8));const short=title.length>max?title.slice(0,max-1)+"…":title;const box=svgNode("g",{});box.append(svgNode("title",{},title),svgNode("rect",{x:p.x-col/2+12,y:p.y-15,width:col-24,height:30,rx:5,class:"node"}),svgNode("text",{x:p.x,y:p.y+4,"text-anchor":"middle"},short));graph.append(box);}
    visual.append(graph);
  }
  async function loadMap(offset=0){
    if(!requireSession())return;
    const epoch=++mapEpoch;detailEpoch++;$("map-prev").disabled=true;$("map-next").disabled=true;const filter=$("map-domain").value;$("map-detail").replaceChildren();$("knowledge-map").replaceChildren();$("map-visual").replaceChildren();$("map-summary").textContent="Chargement du corpus…";
    try{
      const data=await api("/v1/knowledge/map?limit=40&offset="+offset+(filter?"&domain="+encodeURIComponent(filter):""),{auth:true});if(epoch!==mapEpoch)return;
      const select=$("map-domain");select.replaceChildren(new Option("Toutes les disciplines",""));for(const d of data.domains)select.append(new Option(d,d));select.value=filter;
      mapOffset=data.offset;mapNext=data.next_offset;$("map-prev").disabled=mapOffset===0;$("map-next").disabled=mapNext===null;
      $("map-summary").textContent=(data.nodes.length?String(mapOffset+1)+"–"+String(mapOffset+data.nodes.length):"0")+" sur "+data.total+" concept(s) · "+data.edges.length+" lien(s) dans cette page";
      drawMap(data);
      const groups=new Map();for(const node of data.nodes){if(!groups.has(node.domain)){const group=element("section",undefined,"map-domain");group.append(element("h3",node.domain));groups.set(node.domain,group);$("knowledge-map").append(group);}const button=element("button",undefined,"concept");button.type="button";button.dataset.concept=node.id;button.setAttribute("aria-pressed","false");button.append(element("strong",node.title),element("small","Version "+node.revision));button.addEventListener("click",()=>loadConcept(node.id));groups.get(node.domain).append(button);}
      if(!data.nodes.length)$("knowledge-map").append(element("p","Aucun concept disponible."));
    }catch(err){if(epoch===mapEpoch){$("map-summary").textContent="Carte indisponible.";notice(err.message);}}
  }
  async function loadConcept(id){
    if(!requireSession())return;const epoch=++detailEpoch;const target=$("map-detail");target.replaceChildren(element("p","Chargement de la référence…"));
    try{
      const data=await api("/v1/knowledge/concepts/"+encodeURIComponent(id),{auth:true});if(epoch!==detailEpoch)return;
      document.querySelectorAll("[data-concept]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.concept===id)));
      const doc=data.document,card=showResult(target,doc.title,doc.body);card.prepend(element("span","Référence éditoriale · non indépendante","tag"));renderReferences(card,[{...doc,body:undefined}]);if(doc.reviewer)card.append(element("p","Responsable éditorial : "+doc.reviewer));
      const action=element("button","Étudier cette notion →","primary");action.type="button";action.addEventListener("click",()=>{navigate("tutor");$("topic").value=doc.title;$("domain").value=doc.domain;$("topic").focus();});card.append(action);
      if(data.related.length){card.append(element("h3","Concepts associés"));const list=element("div",undefined,"related-list");for(const item of data.related){const button=element("button");button.type="button";button.append(element("strong",item.title),element("small",item.label));button.addEventListener("click",()=>loadConcept(item.id));list.append(button);}card.append(list);}
    }catch(err){if(epoch===detailEpoch){target.replaceChildren();notice(err.message);}}
  }
  $("map-load").addEventListener("click",()=>loadMap());
  $("map-domain").addEventListener("change",()=>loadMap());
  $("map-prev").addEventListener("click",()=>loadMap(Math.max(0,mapOffset-40)));
  $("map-next").addEventListener("click",()=>{if(mapNext!==null)loadMap(mapNext);});



  const synth=globalThis.speechSynthesis, Utterance=globalThis.SpeechSynthesisUtterance;
  const voiceController=synth&&Utterance&&globalThis.AcademyVoice?globalThis.AcademyVoice.controller(synth,Utterance,state=>{
    const labels={idle:"Lecture arrêtée.",speaking:"Lecture en cours…",paused:"Lecture en pause.",complete:"Lecture terminée.",error:"Lecture interrompue par le navigateur.",unavailable:"Voix locale indisponible."};
    $("voice-status").textContent=labels[state]||state;
    $("voice-pause").disabled=state!=="speaking";$("voice-resume").disabled=state!=="paused";$("voice-stop").disabled=!["speaking","paused"].includes(state);
  }):null;
  function refreshVoices(){
    const select=$("voice-select"),previous=select.value;
    const voices=voiceController?globalThis.AcademyVoice.localVoices(synth.getVoices()):[];
    select.replaceChildren();
    if(!voices.length){select.append(new Option("Aucune voix locale détectée",""));select.disabled=true;$("voice-status").textContent="Lecture locale indisponible sur cet appareil.";}
    else{for(const v of voices)select.append(new Option(v.name+" ("+v.lang+")",v.voiceURI));select.disabled=false;if(voices.some(v=>v.voiceURI===previous))select.value=previous;if(!["speaking","paused"].includes(voiceController.state))$("voice-status").textContent="Voix locale disponible. Choisissez une réponse à écouter.";}
    document.querySelectorAll(".voice-read").forEach(b=>b.disabled=!voices.length);
  }
  function stopVoice(){if(voiceController)voiceController.stop();}
  function addVoiceButton(turn){
    const button=element("button","Écouter cette réponse","outline voice-read");button.type="button";button.disabled=$("voice-select").disabled;
    button.addEventListener("click",()=>{
      const text=Array.from(turn.children).filter(n=>["P","SPAN","H3"].includes(n.tagName)&&n.textContent!=="SUPER PROFESSEUR").map(n=>n.textContent).join(". ");
      if(!voiceController||!voiceController.speak(text,$("voice-select").value,Number($("voice-rate").value)))$("voice-status").textContent="Lecture impossible : voix locale indisponible ou texte trop long.";
    });turn.append(button);
  }
  $("voice-rate").addEventListener("input",()=>{$("voice-rate-value").textContent=Number($("voice-rate").value).toLocaleString("fr-FR")+"×";});
  $("voice-pause").addEventListener("click",()=>voiceController?.pause());
  $("voice-resume").addEventListener("click",()=>voiceController?.resume());
  $("voice-stop").addEventListener("click",stopVoice);
  if(synth&&typeof synth.addEventListener==="function")synth.addEventListener("voiceschanged",refreshVoices);
  window.addEventListener("pagehide",stopVoice);
  refreshVoices();

  let dialogueEpoch=0, dialogueContext=null, dialoguePending=false, lastQuestion="";
  function appendTurn(role,title,content){
    const thread=$("dialogue-thread"),turn=element("article",undefined,"dialogue-turn "+role);
    turn.append(element("h3",title));if(content)turn.append(element("p",content));thread.append(turn);
    while(thread.children.length>40)thread.firstElementChild.remove();
    thread.scrollTop=thread.scrollHeight;return turn;
  }
  function resetDialogue(){
    stopVoice();dialogueEpoch++;dialogueContext=null;dialoguePending=false;lastQuestion="";$("dialogue-reset").disabled=false;$("dialogue-mode").value="documented";$("dialogue-context").disabled=true;
    $("dialogue-thread").replaceChildren();$("dialogue-question").value="";$("dialogue-reuse").disabled=true;$("dialogue-context").checked=false;$("dialogue-status").textContent="";busy($("dialogue-form"),false);$("dialogue-reuse").disabled=true;
    appendTurn("professor","SUPER PROFESSEUR","Bienvenue. Choisissez une méthode : références documentées, calcul contrôlé ou questions pédagogiques proposées par un modèle local.");
  }
  async function closeDialogueContext(){
    const id=dialogueContext;if(!id)return true;
    try{await api("/v1/sapiens/contexts/"+encodeURIComponent(id),{method:"DELETE",auth:true});dialogueContext=null;return true;}
    catch(err){$("dialogue-status").textContent="Suppression du contexte serveur non confirmée : "+err.message;return false;}
  }
  $("dialogue-reset").addEventListener("click",async()=>{
    if(dialoguePending)return;
    if(dialogueContext && !await closeDialogueContext())return;
    resetDialogue();
  });
  $("dialogue-reuse").addEventListener("click",()=>{$("dialogue-question").value=lastQuestion;$("dialogue-question").focus();});
  $("dialogue-mode").addEventListener("change",()=>{$("dialogue-context").disabled=$("dialogue-mode").value!=="calculate";});
  $("dialogue-context").disabled=true;
  $("dialogue-form").addEventListener("submit",async e=>{
    e.preventDefault();if(dialoguePending||!requireSession())return;
    const question=$("dialogue-question").value.trim();if(question.length<2||question.length>300)return;
    const mode=$("dialogue-mode").value,useContext=mode==="calculate"&&$("dialogue-context").checked;
    if(!["documented","calculate","draft"].includes(mode))return;
    const epoch=dialogueEpoch;dialoguePending=true;busy(e.currentTarget,true);$("dialogue-reset").disabled=true;
    lastQuestion=question;appendTurn("learner","Vous",question);$("dialogue-question").value="";$("dialogue-status").textContent="Recherche ou calcul en cours…";
    try{
      let data;
      if(mode==="calculate"){
        if(useContext&&!dialogueContext){
          const created=await api("/v1/sapiens/contexts",{method:"POST",auth:true,body:{topic:"Entretien mathématique"}});
          if(epoch!==dialogueEpoch)return;dialogueContext=created.id;
        }
        data=await api("/v1/sapiens/ask",{method:"POST",auth:true,body:{question,context_id:useContext?dialogueContext:null}});
      }else{
        data=await api(mode==="draft"?"/v1/model/draft":"/v1/tutor",{method:"POST",auth:true,body:{topic:question}});
      }
      if(epoch!==dialogueEpoch)return;
      const turn=appendTurn("professor","SUPER PROFESSEUR");
      if(mode==="documented"&&data.status==="curated_reference"){
        turn.append(element("span","Référence éditoriale · non indépendante","tag"));
        for(const exp of data.explanations||[])turn.append(element("p",exp.text+" ["+exp.citation+"]"));
        renderReferences(turn,data.references);if(data.activity)turn.append(element("h3","À vous de réfléchir"),element("p",data.activity));
      }else if(mode==="calculate"&&data.status==="solved"){
        turn.append(element("span","Calcul dans un périmètre contrôlé","tag"),element("p",typeof data.answer==="object"?JSON.stringify(data.answer):String(data.answer)));
        if(data.trace){const details=element("details");details.append(element("summary","Étapes et contrôles"),element("pre",JSON.stringify(data.trace,null,2)));turn.append(details);}
        turn.append(element("p","Ce calcul ne certifie pas une intelligence générale."));
      }else if(mode==="draft"&&data.status==="unverified_model_draft"){
        turn.append(element("span","Brouillon neuronal non vérifié","tag"),element("p",data.draft));renderReferences(turn,data.references);
      }else{turn.append(element("p",data.message||data.reason||"Références ou capacités insuffisantes pour répondre à cette demande."));}
      addVoiceButton(turn);
      $("dialogue-thread").scrollTop=$("dialogue-thread").scrollHeight;
      $("dialogue-status").textContent="Échange terminé.";
    }catch(err){if(epoch===dialogueEpoch){appendTurn("professor","Service indisponible",err.message);$("dialogue-status").textContent="La demande n'a pas abouti."}}
    finally{if(epoch===dialogueEpoch){dialoguePending=false;busy($("dialogue-form"),false);$("dialogue-reuse").disabled=!lastQuestion;$("dialogue-reset").disabled=false;}}
  });

  // GENESIS research practice. Server remains authoritative for stage and grading.
  const practicePath="/v1/science/research-practice";
  const stageNames={induction:"Retrouver une formule",refutation:"Réfuter une affirmation",transfer:"Transférer la méthode"};
  const fieldNames={a:"Coefficient a",b:"Coefficient b",prediction:"Valeur prédite",x:"Contre-exemple x",value:"Valeur de x² − k",compatible:"Mesure compatible avec la tolérance ?"};
  const checkNames={...fieldNames,inside_domain:"Dans le domaine",substitution_correct:"Substitution correcte",refutes_claim:"Réfutation correcte",example_x:"Exemple de contre-exemple"};
  let researchEpoch=0,researchId=null,researchStage=null,researchPending=false,researchNext=null;
  function researchButtons(){
    $("research-start").disabled=researchPending;
    $("research-resume").disabled=researchPending;
    $("research-next").disabled=researchPending;
    busy($("research-attempt"),researchPending);
    $("research-sessions").querySelectorAll("button").forEach(b=>b.disabled=researchPending);
  }
  function resetResearchPractice(){
    researchEpoch++;researchId=null;researchStage=null;researchPending=false;researchNext=null;
    $("research-task").hidden=true;$("research-attempt").hidden=true;$("research-next").hidden=true;
    for(const id of ["research-sessions","research-fields","research-feedback","research-observations","research-evidence"])$(id).replaceChildren();
    $("research-question").textContent="";$("research-stage").textContent="";$("research-practice-status").textContent="";
    researchButtons();
  }
  function researchEvidence(rows){
    const target=$("research-evidence");target.replaceChildren();
    if(!rows?.length)return;
    target.append(element("h3","Résultats de pratique"));
    const list=element("ul");
    for(const row of rows)list.append(element("li",(stageNames[row.stage]||row.stage)+" : "+(row.correct?"réussie":"à retravailler")));
    target.append(list,element("p",rows.filter(r=>r.correct).length+" / 3 étapes réussies. Ceci ne prouve ni la maîtrise ni le travail sans assistance."));
  }
  function researchQuestion(question,stage){
    if(!question||!Object.hasOwn(stageNames,question.stage)||!Number.isInteger(stage)||stage<1||stage>3)throw new Error("Étape indisponible.");
    researchStage=stage;researchNext=null;
    $("research-task").hidden=false;$("research-attempt").hidden=false;$("research-next").hidden=true;
    $("research-stage").textContent="Étape "+stage+" / 3 · "+stageNames[question.stage];
    $("research-question").textContent=question.question;
    $("research-feedback").replaceChildren();
    const observations=$("research-observations");observations.replaceChildren();
    if(Array.isArray(question.observations)){
      const table=element("table",undefined,"research-table");
      const head=element("thead"),hr=element("tr");
      for(const title of ["x","y"]){const th=element("th",title);th.scope="col";hr.append(th);}
      head.append(hr);table.append(head);
      const body=element("tbody");
      for(const row of question.observations){const tr=element("tr");tr.append(element("td",row.x),element("td",row.y));body.append(tr);}
      table.append(body);observations.append(table);
    }
    if(question.k!==undefined)observations.append(element("p","k = "+question.k+" · Domaine : ["+question.domain.join(" ; ")+"]"));
    if(question.prediction_x!==undefined)observations.append(element("p","Prédire pour x = "+question.prediction_x));
    if(question.measurement!==undefined)observations.append(element("p","Mesure proposée : "+question.measurement+" · Tolérance absolue : "+question.absolute_tolerance));
    const fields=$("research-fields");fields.replaceChildren();
    for(const key of question.fields){
      if(!Object.hasOwn(fieldNames,key))throw new Error("Champ inattendu.");
      const id="research-field-"+key,label=element("label",fieldNames[key]);label.htmlFor=id;
      const input=element(key==="compatible"?"select":"input");input.id=id;input.name=key;input.required=true;
      if(key==="compatible"){for(const [value,caption] of [["","Choisir"],["true","Oui"],["false","Non"]]){const opt=element("option",caption);opt.value=value;input.append(opt);}}
      else{input.type="text";input.maxLength=64;input.autocomplete="off";}
      fields.append(label,input);
    }
    $("research-stage").focus({preventScroll:true});
  }
  function researchProgress(data){
    researchId=data.id;researchNext=null;
    $("research-task").hidden=false;$("research-next").hidden=true;
    $("research-feedback").replaceChildren();$("research-fields").replaceChildren();$("research-observations").replaceChildren();$("research-question").textContent="";
    researchEvidence(data.practice_evidence);
    if(data.completed||data.expired){
      researchStage=null;$("research-attempt").hidden=true;
      $("research-stage").textContent=data.completed?"Parcours terminé":"Exercice expiré";
      $("research-practice-status").textContent=data.completed?"Résultats enregistrés.":"Délai écoulé. Vous pouvez commencer un autre exercice.";
    }else{researchQuestion(data.next_question,data.next_stage);$("research-practice-status").textContent="Étape enregistrée retrouvée.";}
  }
  async function researchAction(callback){
    if(researchPending||!requireSession())return;
    const epoch=++researchEpoch;researchPending=true;researchButtons();
    try{await callback(epoch);}catch(err){if(epoch===researchEpoch)$("research-practice-status").textContent=err.message+" Utilisez Reprendre / actualiser si une demande a pu être enregistrée.";}
    finally{if(epoch===researchEpoch){researchPending=false;researchButtons();}}
  }
  $("research-start").addEventListener("click",()=>researchAction(async epoch=>{
    const data=await api(practicePath,{method:"POST",body:{},auth:true});
    if(epoch!==researchEpoch)return;
    researchId=data.id;$("research-sessions").replaceChildren();researchEvidence([]);
    researchQuestion(data.question,data.stage_number);
    $("research-practice-status").textContent="Exercice démarré · valable une heure.";
  }));
  $("research-resume").addEventListener("click",()=>researchAction(async epoch=>{
    if(researchId){
      const data=await api(practicePath+"/"+encodeURIComponent(researchId),{auth:true});
      if(epoch===researchEpoch)researchProgress(data);
      return;
    }
    const data=await api(practicePath,{auth:true});
    if(epoch!==researchEpoch)return;
    const target=$("research-sessions");target.replaceChildren();
    if(!data.sessions.length){$("research-practice-status").textContent="Aucun exercice actif. Commencez un nouveau parcours.";return;}
    for(const [i,session] of data.sessions.entries()){
      const button=element("button","Reprendre l’exercice "+(i+1)+" · "+session.stages_completed+"/3 étapes","outline");button.type="button";
      button.addEventListener("click",()=>researchAction(async current=>{
        const progress=await api(practicePath+"/"+encodeURIComponent(session.id),{auth:true});
        if(current!==researchEpoch)return;
        target.replaceChildren();researchProgress(progress);
      }));target.append(button);
    }
    $("research-practice-status").textContent="Choisissez un exercice actif.";
  }));
  $("research-attempt").addEventListener("submit",e=>{
    e.preventDefault();
    researchAction(async epoch=>{
      if(!researchId||!researchStage)return;
      const response={};
      for(const input of $("research-fields").querySelectorAll("input,select"))response[input.name]=input.name==="compatible"?input.value==="true":input.value.trim();
      const result=await api(practicePath+"/"+encodeURIComponent(researchId)+"/attempt",{method:"POST",auth:true,body:{stage:researchStage,response}});
      if(epoch!==researchEpoch)return;
      $("research-attempt").hidden=true;$("research-fields").replaceChildren();researchStage=null;
      const target=$("research-feedback");target.replaceChildren();
      target.append(element("h3",result.feedback.correct?"Démarche réussie":"Démarche à retravailler"));
      for(const [key,ok] of Object.entries(result.feedback.checks))target.append(element("p",(checkNames[key]||key)+" : "+(ok?"correct":"à corriger")));
      target.append(element("h3","Méthode de correction"),element("p",result.feedback.correction.method));
      for(const [key,value] of Object.entries(result.feedback.correction))if(key!=="method")target.append(element("p",(checkNames[key]||key)+" : "+(typeof value==="boolean"?(value?"Oui":"Non"):value)));
      researchEvidence(result.practice_evidence);
      researchNext=result.completed?null:{question:result.next_question,stage:result.next_stage};
      $("research-next").hidden=!researchNext;
      $("research-practice-status").textContent=result.completed?"Parcours terminé. Résultats enregistrés.":"Correction disponible. Passez à l’étape suivante quand vous êtes prêt.";
    });
  });
  $("research-next").addEventListener("click",()=>{
    if(researchPending||!researchNext||!requireSession())return;
    const next=researchNext;researchQuestion(next.question,next.stage);
    $("research-practice-status").textContent="Nouvelle étape. Formulez votre propre réponse.";
  });
  resetDialogue();
  navigate(Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):"home",false);

  api("/health").then(data=>{$("system").textContent="Système local · v"+data.version;}).catch(()=>{$("system").textContent="Système indisponible";});
  api("/engines").then(rows=>{const target=$("engines");const status={implemented:"Implémenté",prototype:"Prototype",contract_only:"Contrat uniquement",planned:"Planifié"};for(const row of rows){const item=element("div",undefined,"engine");item.append(element("strong",row.name+" · "+(status[row.status]||row.status)),element("p",row.mission));target.append(item);}}).catch(()=>{$("engines").textContent="État des moteurs indisponible.";});
})();
