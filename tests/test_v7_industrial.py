import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_industrial_controls():
    for ident in ('objectselect','shiftx','shifty','replaceobject','moveobject','rotateobject','deleteobject','showdimension'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'resetDesign();resetIndustrial();resetSolid();resetDynamics();resetArchive();show' in SCRIPT
    assert 'updateSelection();annotateSelection()' in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_transformations():
    funcs = SCRIPT[SCRIPT.index('function coord('):SCRIPT.index('function drawDesign(')]
    funcs += SCRIPT[SCRIPT.index('function signedShift('):SCRIPT.index('function selectedObject(')]
    checks = r'''
const assert=require('node:assert/strict');
const line=geometry('line',['20','20','23','24']);
const rotated=transformObject(line,'rotate');
assert.deepEqual([rotated.u,rotated.v,rotated.length],[16,23,5]);
assert.equal(line.u,23);
const rect=geometry('rect',['10','20','30','50']);
assert.deepEqual(transformObject(rect,'rotate'),{kind:'rect',x:10,y:20,w:30,h:20});
const circle=geometry('circle',['50','50','55','50']);
assert.deepEqual(transformObject(circle,'move',-10,5),{kind:'circle',x:40,y:55,r:5});
assert.deepEqual(transformObject(circle,'rotate'),circle);
assert.equal(signedShift('-12,25'),-12.25);
for(const x of ['NaN','1e2','201','-201',''])assert.throws(()=>signedShift(x));
assert.throws(()=>transformObject(circle,'move',-49,0));
assert.throws(()=>transformObject(line,'move',Infinity,0));
assert.throws(()=>transformObject(rect,'unknown'));
assert.throws(()=>transformObject(geometry('line',['0','0','1','1']),'rotate'));
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
