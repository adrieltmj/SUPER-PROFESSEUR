/* Local mathematical previews, never authoritative experiment results. */
(function(root){
  "use strict";
  const LIMIT=1e9;
  function number(value){
    if(typeof value!=="string" || value.length>64)return NaN;
    const text=value.trim().replace(",",".");
    const match=/^([+-]?(?:\d+(?:\.\d*)?|\.\d+))(?:\/([+-]?\d+))?$/.exec(text);
    if(!match)return NaN;
    const n=Number(match[1])/(match[2]===undefined?1:Number(match[2]));
    return Number.isFinite(n)&&Math.abs(n)<=LIMIT?n:NaN;
  }
  function series(protocol,inputs){
    const v=Object.fromEntries(Object.entries(inputs).map(([key,value])=>[key,number(value)]));
    if(Object.values(v).some(x=>!Number.isFinite(x)))return null;
    let x,y,selected,fn,signed=false;
    switch(protocol){
      case "constant-acceleration-v1":
        if(!["velocity","acceleration","seconds"].every(k=>Number.isFinite(v[k]))||v.seconds<0)return null;
        x="Temps (s)";y="Déplacement (m)";selected=v.seconds;fn=t=>v.velocity*t+v.acceleration*t*t/2;break;
      case "kinetic-energy-v1":
        if(!(v.mass>0)||!Number.isFinite(v.velocity))return null;
        x="Vitesse (m/s)";y="Énergie (J)";selected=v.velocity;fn=u=>v.mass*u*u/2;signed=true;break;
      case "ohm-law-v1":
        if(!(v.resistance>=0)||!Number.isFinite(v.current))return null;
        x="Courant (A)";y="Tension (V)";selected=v.current;fn=i=>v.resistance*i;signed=true;break;
      case "pendulum-small-angle-squared-v1":
        if(!(v.length>0)||!(v.gravity>0))return null;
        x="Longueur (m)";y="T² / (4π²) (s²)";selected=v.length;fn=l=>l/v.gravity;break;
      default:return null;
    }
    const extent=Math.max(1,Math.min(LIMIT,Math.abs(selected)*1.25));
    const from=signed&&selected<0?-extent:0, to=signed&&selected<0?0:extent;
    const points=Array.from({length:41},(_,i)=>{const a=from+(to-from)*i/40;return {x:a,y:fn(a)};});
    const marker={x:selected,y:fn(selected)};
    if(!Number.isFinite(marker.y)||points.some(p=>!Number.isFinite(p.y)))return null;
    const minY=Math.min(0,marker.y,...points.map(p=>p.y)),maxY=Math.max(0,marker.y,...points.map(p=>p.y));
    return {x,y,points,marker,from,to,minY,maxY:minY===maxY?minY+1:maxY};
  }
  const api=Object.freeze({number,series});
  if(typeof module==="object"&&module.exports)module.exports=api;
  else root.AcademyCharts=api;
})(globalThis);
