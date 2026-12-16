import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_design_shell_and_reset():
    for ident in ('design','designcanvas','designmeasure','addshape','undoshape','clearshape'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'data-panel="design"' in HTML
    assert 'resetForms();resetScratch();resetDesign();' in SCRIPT
    assert 'shapes.length>=128' in SCRIPT
    assert 'innerHTML' not in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_geometry_and_dimensions():
    funcs = SCRIPT[SCRIPT.index('function coord('):SCRIPT.index('function drawDesign(')]
    checks = r'''
const assert=require('node:assert/strict');
assert.equal(geometry('line',['0','0','3','4']).length,5);
assert.deepEqual(geometry('rect',['30','20','10','5']),{kind:'rect',x:10,y:5,w:20,h:15});
assert.equal(geometry('circle',['50','50','53','54']).r,5);
assert.equal(dimension(geometry('line',['0','0','1','1'])),'L = 1.41 mm');
assert.equal(coord('12,25',200),12.25);
for(const [k,a] of [['line',['0','0','0','0']],['rect',['1','2','1','3']],['circle',['0','0','1','1']],['line',['0','0','201','1']],['line',['NaN','0','1','1']],['line',['1e2','0','1','1']],['unknown',['0','0','1','1']]])assert.throws(()=>geometry(k,a));
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
