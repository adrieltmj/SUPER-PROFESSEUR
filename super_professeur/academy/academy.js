"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const pages = {home:"Vue d'ensemble",tutor:"Professeur",library:"Bibliothèque",lessons:"Apprentissage",research:"Recherche",lab:"Laboratoire",progress:"Mon parcours"};
  let token = null, username = null, activeLesson = null, hintIndex = 0, hintCount = 0, lessonRequest = 0;
  const notice = message => { $("notice").textContent = message || ""; $("notice").hidden = !message; };
  function element(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=String(text); if(cls)n.className=cls; return n; }
  function clearSession() { resetLab(); $("reason-result").replaceChildren(); token=null; username=null; $("account").textContent="Se connecter"; $("progress-result").replaceChildren(); $("tutor-result").replaceChildren(); $("library-result").replaceChildren(); $("research-result").replaceChildren(); }
  async function api(path,{method="GET",body,auth=false}={}) {
    if(auth && !token) throw new Error("Connectez-vous pour accéder à cet espace.");
    const headers={Accept:"application/json"};
    const usedToken=token;
    if(auth)headers.Authorization="Bearer "+usedToken;
    if(body!==undefined)headers["Content-Type"]="application/json";
    const response=await fetch(path,{method,headers,body:body===undefined?undefined:JSON.stringify(body),credentials:"omit",cache:"no-store",redirect:"error"});
    if(response.status===401 && auth){if(token===usedToken)clearSession();throw new Error("Session expirée. Veuillez vous reconnecter.");}
    if(!response.ok){const messages={401:"Identifiants incorrects.",409:"Impossible de créer ce compte.",422:"Données invalides. Vérifiez les champs.",429:"Trop de tentatives. Réessayez plus tard.",503:"Service indisponible."};throw new Error(messages[response.status]||"Impossible de terminer la demande ("+response.status+").");}
    const data=await response.json();
    if(auth && token!==usedToken)throw new Error("Session modifiée. Réessayez.");
    return data;
  }
  function navigate(page) {
    if(!Object.hasOwn(pages,page))return;
    document.querySelectorAll("[data-view]").forEach(n=>n.hidden=n.dataset.view!==page);
    document.querySelectorAll("[data-page]").forEach(n=>{if(n.dataset.page===page)n.setAttribute("aria-current","page");else n.removeAttribute("aria-current");});
    $("page-title").textContent=pages[page]; notice(""); $("main").focus({preventScroll:true});window.scrollTo(0,0);
    if(page==="lessons")loadLessons();
    if(page==="lab" && token)loadProtocols();
    if(page==="progress" && token)loadProgress();
  }
  document.querySelectorAll("[data-page]").forEach(n=>n.addEventListener("click",()=>navigate(n.dataset.page)));
  document.querySelectorAll("[data-go]").forEach(n=>n.addEventListener("click",()=>navigate(n.dataset.go)));
  document.querySelectorAll("[data-topic]").forEach(n=>n.addEventListener("click",()=>{navigate("tutor");$("topic").value=n.dataset.topic;$("domain").value=n.dataset.domain;$("topic").focus();}));
  function requireSession(){if(token)return true;$("auth-message").textContent="Connectez-vous pour continuer.";$("auth-dialog").showModal();return false;}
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
  $("account").addEventListener("click",async()=>{if(!token){$("auth-message").textContent="";$("auth-dialog").showModal();return;}try{await api("/auth/logout",{method:"POST",auth:true});clearSession();notice("Vous êtes déconnecté.");}catch(e){clearSession();notice("Session locale effacée ; déconnexion serveur non confirmée.");}});
  $("close-dialog").addEventListener("click",()=>$("auth-dialog").close());
  $("auth-dialog").addEventListener("close",()=>{$("password").value="";});
  $("auth-form").addEventListener("submit",async e=>{
    e.preventDefault();const form=e.currentTarget, mode=e.submitter?.value||"login";
    const body={username:$("username").value.trim(),password:$("password").value};
    busy(form,true);$("auth-message").textContent="";
    try{if(mode==="register"){await api("/auth/register",{method:"POST",body});$("auth-message").textContent="Compte créé. Connectez-vous maintenant.";return;}
      const data=await api("/auth/login",{method:"POST",body});token=data.access_token;username=body.username;$("account").textContent=username+" · Déconnexion";$("auth-dialog").close();notice("Connexion réussie. Vous pouvez soumettre votre question.");if(!$("protocol").closest("[data-view]").hidden)loadProtocols();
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
  let lastExperiment=null, labEpoch=0;
  function resetLab(){labEpoch++;lastExperiment=null;$("lab-result").replaceChildren(element("p","Les résultats apparaîtront après le calcul."));$("lab-reproduction").replaceChildren();$("lab-reproduce").disabled=true;$("link-experiment").checked=false;$("link-experiment").disabled=true;$("hypotheses").replaceChildren();$("hypothesis-status").textContent="";$("hypothesis-question").value="";$("hypothesis-method").value="";}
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
      target.append(element("h3","Hypothèses du modèle"),element("p",data.assumptions),element("p","Empreinte SHA-256 : "+data.sha256,"checksum"));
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

  api("/health").then(data=>{$("system").textContent="Système local · v"+data.version;}).catch(()=>{$("system").textContent="Système indisponible";});
  api("/engines").then(rows=>{const target=$("engines");const status={implemented:"Implémenté",prototype:"Prototype",contract_only:"Contrat uniquement",planned:"Planifié"};for(const row of rows){const item=element("div",undefined,"engine");item.append(element("strong",row.name+" · "+(status[row.status]||row.status)),element("p",row.mission));target.append(item);}}).catch(()=>{$("engines").textContent="État des moteurs indisponible.";});
})();
