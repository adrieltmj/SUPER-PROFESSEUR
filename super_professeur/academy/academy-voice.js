/* Explicit, local-service-only browser speech synthesis. No network or microphone. */
(function(root){
  "use strict";
  const MAX_TEXT=12000,CHUNK=240;
  function localVoices(voices){
    return Array.from(voices||[]).filter(v=>v&&v.localService===true&&typeof v.voiceURI==="string"&&v.voiceURI.length>0)
      .sort((a,b)=>Number(/^fr(?:-|$)/i.test(b.lang||""))-Number(/^fr(?:-|$)/i.test(a.lang||""))||String(a.name).localeCompare(String(b.name)));
  }
  function chunks(text){
    if(typeof text!=="string"||!text.trim()||text.length>MAX_TEXT)return [];
    const out=[];let remaining=text.replace(/\s+/g," ").trim();
    while(remaining.length>CHUNK){
      let cut=remaining.lastIndexOf(" ",CHUNK);
      if(cut<CHUNK/2)cut=CHUNK;
      if(/[\uD800-\uDBFF]/.test(remaining[cut-1]))cut--;
      out.push(remaining.slice(0,cut));remaining=remaining.slice(cut).trimStart();
    }
    if(remaining)out.push(remaining);
    return out;
  }
  function controller(synth,Utterance,onStatus=()=>{}){
    let generation=0,state="idle",active=null;
    const emit=(value)=>{state=value;onStatus(value);};
    const stop=()=>{generation++;active=null;synth.cancel();emit("idle");};
    function speak(text,uri,rate){
      const selected=localVoices(synth.getVoices()).find(v=>v.voiceURI===uri);
      const parts=chunks(text);
      if(!selected||!parts.length||!Number.isFinite(rate)||rate<0.7||rate>1.3)return false;
      stop();const current=generation;let index=0;
      function next(){
        if(current!==generation)return;
        if(index===parts.length){active=null;emit("complete");return;}
        // Recheck local availability before each utterance; never substitute a remote voice.
        const voice=localVoices(synth.getVoices()).find(v=>v.voiceURI===uri);
        if(!voice){active=null;emit("unavailable");return;}
        const u=new Utterance(parts[index++]);active=u;u.voice=voice;u.lang=voice.lang;u.rate=rate;
        u.onend=()=>{if(current===generation&&active===u)next();};
        u.onerror=()=>{if(current===generation&&active===u){generation++;active=null;synth.cancel();emit("error");}};
        emit("speaking");try{synth.speak(u);}catch{generation++;active=null;emit("error");}
      }
      next();return true;
    }
    return {speak,stop,pause(){if(state==="speaking"){synth.pause();emit("paused");}},resume(){if(state==="paused"){synth.resume();emit("speaking");}},get state(){return state;}};
  }
  const api=Object.freeze({localVoices,chunks,controller});
  if(typeof module==="object"&&module.exports)module.exports=api;else root.AcademyVoice=api;
})(globalThis);
