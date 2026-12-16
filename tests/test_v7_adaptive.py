import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_resource_panel():
    for ident in ('titan','titanmode','titanstatus'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'data-panel="titan"' in HTML
    assert 'GPU non mesuré' in SCRIPT
    assert 'now-dynLast<dynFrameInterval' in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_profiles():
    funcs=SCRIPT[SCRIPT.index('function chooseTitanProfile('):SCRIPT.index('function applyTitan(')]
    checks=r'''
const assert=require('node:assert/strict');
for(const [cpu,ram,reduce,economy,fps] of [[undefined,undefined,false,false,10],[8,undefined,false,false,10],[4,4,false,false,20],[8,8,false,false,30],[16,16,true,false,10],[16,16,false,true,10],[NaN,8,false,false,10],[8,Infinity,false,false,10],[2,8,false,false,10]])assert.equal(chooseTitanProfile(cpu,ram,reduce,economy).fps,fps);
assert.equal(chooseTitanProfile('8',8,false,false).cpu,null);
assert.equal(chooseTitanProfile(8,-1,false,false).ram,null);
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
    subprocess.run(['node','--check'],input=SCRIPT,text=True,check=True,timeout=10)
