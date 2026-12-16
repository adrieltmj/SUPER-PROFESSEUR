import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_dynamics_panel_and_stop():
    for ident in ('cosmos','dynmass','dynspring','dynamp','dynplay','dynpause','dyntime','dyncanvas','orbitplay','orbitpause'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'resetSolid();resetDynamics();resetArchive();show' in SCRIPT
    assert "document.addEventListener('visibilitychange',stopDynamics)" in SCRIPT
    assert "window.addEventListener('pagehide',stopDynamics)" in SCRIPT
    assert 'now-dynStart>=60000' in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_harmonic_model():
    funcs = SCRIPT[SCRIPT.index('function dynamicNumber('):SCRIPT.index('function stopDynamics(')]
    checks = r'''
const assert=require('node:assert/strict');
const r=oscillator(1,4,0.5,0);assert.equal(r.x,0.5);assert.equal(r.acceleration,-2);assert.equal(r.energy,0.5);assert.equal(r.period,Math.PI);
const q=oscillator(1,4,0.5,Math.PI/4);assert.ok(Math.abs(q.x)<1e-12);assert.equal(q.v,-1);
for(const m of [0.1,1,100])for(const k of [0.1,4,100])for(const a of [0,0.5,10])for(const t of [0,0.1,12,60]){const x=oscillator(m,k,a,t);assert.ok(Math.abs(x.energy-k*a*a/2)<1e-9);assert.ok(Math.abs(x.x)<=a+1e-12);}
assert.equal(dynamicNumber('0,25',0.1,100),0.25);
for(const v of ['NaN','1e2','-1','101',''])assert.throws(()=>dynamicNumber(v,0.1,100));
for(const v of [[0,4,1,0],[1,101,1,0],[1,4,11,0],[1,4,1,61],[Infinity,4,1,0]])assert.throws(()=>oscillator(...v));
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_animation_lifecycle():
    start = SCRIPT.index('let dynModel=')
    state = SCRIPT[start:SCRIPT.index('function dynamicNumber(',start)]
    stop = SCRIPT[SCRIPT.index('function stopDynamics('):SCRIPT.index('function drawDynamics(')]
    tick = SCRIPT[SCRIPT.index('function dynamicVisible('):SCRIPT.index("$('dynapply').onclick")]
    checks = r'''
const assert=require('node:assert/strict');
const elements={workspace:{hidden:false},daedalus:{hidden:false},cosmos:{hidden:false},solidyaw:{value:'35'},dynrate:{value:'1'}};
const $=k=>elements[k];let token='fixture',document={hidden:false},next=0,pending=new Map(),draws=0;
function requestAnimationFrame(fn){pending.set(++next,fn);return next}
function cancelAnimationFrame(id){pending.delete(id)}
function drawSolid(){draws++}function drawDynamics(){draws++}
function fire(t){const [id,fn]=pending.entries().next().value;pending.delete(id);fn(t)}
startDynamics('orbit');assert.equal(pending.size,1);fire(0);fire(20);assert.equal(draws,1);fire(100);assert.equal(Number(elements.solidyaw.value),38);
startDynamics('oscillator');assert.equal(pending.size,1);fire(200);fire(300);assert.ok(Math.abs(dynTime-0.1)<1e-12);
document.hidden=true;fire(400);assert.equal(pending.size,0);assert.equal(dynKind,null);
document.hidden=false;startDynamics('orbit');fire(500);fire(60500);assert.equal(pending.size,0);
startDynamics('oscillator');fire(70000);dynTime=59.99;fire(70100);assert.equal(dynTime,60);assert.equal(pending.size,0);
token='';startDynamics('orbit');assert.equal(pending.size,0);
'''
    subprocess.run(['node','-e',state+stop+tick+checks],check=True,timeout=10)
