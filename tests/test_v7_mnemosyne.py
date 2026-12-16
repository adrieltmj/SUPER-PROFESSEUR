import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_archive_panel():
    for ident in ('mnemosyne','savework','workfile','replacework','loadwork'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'resetDynamics();resetArchive();show' in SCRIPT
    assert 'invalidate(\'conditions\');clearChart();show' in SCRIPT
    assert 'innerHTML' not in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_archive_roundtrip_and_rejection():
    parts = [SCRIPT[SCRIPT.index(a):SCRIPT.index(b)] for a,b in [('const unitOptions=', 'function addRow('),('function canonical(', 'function resetForms('),('function transformObject(', 'function selectedObject('),('const archiveVersion=', 'function collectDraft(')]]
    checks = r'''
const assert=require('node:assert/strict');
(async()=>{
const d={scratch:'Notes µm',shapes:[{kind:'line',x:0,y:0,u:3,v:4,length:5}],math:{question:'12',expression:'N1',percent:false,rows:[{ref:'N1',value:'12',unit:'count',domain:'positive',source:'s1'}]},science:{hypothesis:'test',method:'mesure',groups:'2',conditions:[],observations:[]}};
const a=await packDraft(d);assert.deepEqual(await unpackDraft(JSON.stringify(a)),d);
const wrong=structuredClone(a);wrong.draft.scratch='changed';await assert.rejects(()=>unpackDraft(JSON.stringify(wrong)));
for(const patch of [{token:'secret'},{shapes:[{kind:'circle',x:0,y:0,r:3}]},{scratch:'x'.repeat(50001)}])await assert.rejects(()=>packDraft({...d,...patch}));
await assert.rejects(()=>unpackDraft('x'.repeat(524289)));await assert.rejects(()=>unpackDraft(JSON.stringify({...a,version:'other'})));
const fake=structuredClone(d);fake.shapes[0].length=99;assert.equal((await unpackDraft(JSON.stringify(await packDraft(fake)))).shapes[0].length,5);
})().catch(e=>{console.error(e);process.exitCode=1});
'''
    subprocess.run(['node','-e','\n'.join(parts)+checks],check=True,timeout=10)
