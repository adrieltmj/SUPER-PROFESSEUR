import json
import shutil
import subprocess
import hashlib
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_structured_panels():
    for ident in ('mathquestion','expression','mathrows','conditions','observationrows','evidencehash'):
        assert HTML.count(f'id="{ident}"') == 1
    for ident in ('calculation','protocol','observations','commitment'):
        assert f'id="{ident}"' not in HTML
    assert 'resetForms();resetScratch();resetDesign();resetIndustrial();resetSolid();resetDynamics();resetArchive();show(\'Déconnecté.\');' in SCRIPT
    assert 'innerHTML' not in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_javascript_payload_and_hash():
    funcs = SCRIPT[SCRIPT.index('function calculationPayload('):SCRIPT.index('function resetForms(')]
    data = [{'id':'r1','unit':'µm','value':'2','protocol_sha256':'a'*64}]
    expected = hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    checks = r'''
const assert=require('node:assert/strict');
(async()=>{
const rows=[{ref:'N2',value:'12',unit:'ml/min',domain:'positive',source:'s1'}, {ref:'N3',value:'',unit:'min',domain:'positive',source:''}];
const result=calculationPayload('Serial 99. 12 ml/min.','N2*N3',rows,false);
assert.equal(result.quantity_fields.N2,'q2');assert.equal(result.evidence.length,1);assert.equal(result.requirements.q3.unit,'min');
assert.throws(()=>calculationPayload('q','N2+N2',[rows[0],rows[0]],false));
assert.throws(()=>calculationPayload('q','N2',[{...rows[0],source:''}],false));
assert.throws(()=>observationPayload([],null));
assert.equal(observationPayload([{id:'r1'}],{protocol_sha256:'a'.repeat(64)})[0].protocol_sha256,'a'.repeat(64));
assert.equal(await localHash(DATA),EXPECTED);
})().catch(e=>{console.error(e);process.exitCode=1});
'''.replace('DATA',json.dumps(data,ensure_ascii=False)).replace('EXPECTED',json.dumps(expected))
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
