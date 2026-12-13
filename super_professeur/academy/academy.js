"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const pages = {home:"Vue d'ensemble",tutor:"Professeur",library:"Bibliothèque",lessons:"Apprentissage",research:"Recherche",progress:"Mon parcours"};
  let token = null, username = null, activeLesson = null, hintIndex = 0, hintCount = 0, lessonRequest = 0;
  const notice = message => { $("notice").textContent = message || ""; $("notice").hidden = !message; };
  function element(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=String(text); if(cls)n.className=cls; return n; }
  function clearSession() { token=null; username=null; $("account").textContent="Se connecter"; $("progress-result").replaceChildren(); $("tutor-result").replaceChildren(); $("library-result").replaceChildren(); $("research-result").replaceChildren(); }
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
      const data=await api("/auth/login",{method:"POST",body});token=data.access_token;username=body.username;$("account").textContent=username+" · Déconnexion";$("auth-dialog").close();notice("Connexion réussie. Vous pouvez soumettre votre question.");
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
  api("/health").then(data=>{$("system").textContent="Système local · v"+data.version;}).catch(()=>{$("system").textContent="Système indisponible";});
  api("/engines").then(rows=>{const target=$("engines");const status={implemented:"Implémenté",prototype:"Prototype",contract_only:"Contrat uniquement",planned:"Planifié"};for(const row of rows){const item=element("div",undefined,"engine");item.append(element("strong",row.name+" · "+(status[row.status]||row.status)),element("p",row.mission));target.append(item);}}).catch(()=>{$("engines").textContent="État des moteurs indisponible.";});
})();
