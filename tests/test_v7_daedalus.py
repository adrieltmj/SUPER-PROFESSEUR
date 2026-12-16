import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_daedalus_panel():
    for ident in ('daedalus','solidcanvas','solidtype','solidyaw','solidpitch','solidview','solidmeasure'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'data-panel="daedalus"' in HTML
    assert 'resetIndustrial();resetSolid();resetDynamics();resetArchive();show' in SCRIPT
    assert 'innerHTML' not in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_solid_geometry():
    funcs = SCRIPT[SCRIPT.index('function solidDimension('):SCRIPT.index('function solidLabels(')]
    checks = r'''
const assert=require('node:assert/strict');
const box=solidGeometry('box',['2','3','4']);assert.equal(box.volume,24);assert.equal(box.edges.length,12);
const sphere=solidGeometry('sphere',['3','','']);assert.equal(sphere.volume,36*Math.PI);assert.equal(sphere.edges.length,72);
const cylinder=solidGeometry('cylinder',['2','','5']);assert.equal(cylinder.volume,20*Math.PI);assert.equal(cylinder.edges.length,56);
assert.equal(solidDimension('12,25'),12.25);
for(const v of ['0','201','NaN','1e2','-1',''])assert.throws(()=>solidDimension(v));
assert.throws(()=>solidGeometry('unknown',['2','3','4']));
assert.deepEqual(solidProject([1,0,0],0,0,1,'orthographic'),[235,120]);
assert.deepEqual(solidProject([0,0,0],180,80,1,'perspective'),[160,120]);
for(const model of [box,sphere,cylinder])for(const [p,q] of model.edges)for(const vertex of [p,q])for(const mode of ['orthographic','perspective']){const [x,y]=solidProject(vertex,35,25,model.extent,mode);assert.ok(x>=0&&x<=320&&y>=0&&y<=240);}
assert.throws(()=>solidProject([0,0,0],181,0,1,'orthographic'));
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
