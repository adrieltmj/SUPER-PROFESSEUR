const test=require("node:test"),assert=require("node:assert/strict");
const {localVoices,chunks,controller}=require("../super_professeur/academy/academy-voice.js");
const fr={voiceURI:"fr-local",lang:"fr-FR",name:"French",localService:true};
const en={voiceURI:"en-local",lang:"en-US",name:"English",localService:true};
const remote={voiceURI:"remote",lang:"fr-FR",name:"Cloud",localService:false};
test("only declared local voices, French first",()=>{assert.deepEqual(localVoices([remote,en,fr,{voiceURI:"unknown"}]),[fr,en]);});
test("bounded chunks preserve text and Unicode",()=>{const text=("Énergie et mouvement. ").repeat(50).trim();const result=chunks(text);assert.ok(result.every(s=>s.length<=240));assert.equal(result.join(" "),text);assert.deepEqual(chunks("x".repeat(12001)),[]);assert.ok(chunks("😀".repeat(300)).every(s=>!/[\uD800-\uDBFF]$/.test(s)));});
function fixture(){let voices=[fr,remote];const spoken=[],states=[];const synth={getVoices:()=>voices,speak:u=>spoken.push(u),cancel(){},pause(){},resume(){}};class U{constructor(text){this.text=text;}}return {spoken,states,setVoices:v=>voices=v,c:controller(synth,U,s=>states.push(s))};}
test("explicit reading, pause, resume and stop",()=>{const f=fixture();assert.equal(f.c.speak("Bonjour","remote",1),false);assert.equal(f.spoken.length,0);assert.equal(f.c.speak("Bonjour","fr-local",1),true);assert.equal(f.spoken[0].voice,fr);f.c.pause();assert.equal(f.c.state,"paused");f.c.resume();assert.equal(f.c.state,"speaking");f.c.stop();f.spoken[0].onend();assert.equal(f.c.state,"idle");assert.equal(f.spoken.length,1);});
test("chunk sequence stops if local voice disappears",()=>{const f=fixture();f.c.speak("science ".repeat(80),"fr-local",1);f.setVoices([remote]);f.spoken[0].onend();assert.equal(f.c.state,"unavailable");assert.equal(f.spoken.length,1);});
test("completion and invalid rate",()=>{const f=fixture();assert.equal(f.c.speak("Bonjour","fr-local",2),false);assert.equal(f.c.speak("Bonjour","fr-local",1),true);f.spoken[0].onend();assert.equal(f.c.state,"complete");});
