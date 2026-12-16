import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, SCRIPT


def test_workspace_panels_and_invalidation():
    for ident in ('editor','scratch','sciencechart','chartcondition','chartrows'):
        assert HTML.count(f'id="{ident}"') == 1
    assert 'data-panel="editor"' in HTML
    assert 'resetForms();resetScratch();' in SCRIPT
    assert "$('evidencehash').value='';clearChart()" in SCRIPT
    assert 'show(result);renderAudit(committed,result)' in SCRIPT
    assert all(x not in SCRIPT for x in ('innerHTML','eval(', 'localStorage','sessionStorage'))


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_exact_chart_projection():
    funcs = SCRIPT[SCRIPT.index('function fraction('):SCRIPT.index('function clearChart(')]
    checks = r'''
const assert=require('node:assert/strict');
const c={id:'a',lower:'1/3',upper:'2/3'};
const trace=[{condition:'a',interval:['0','1'],status:'inconclusive'}, {condition:'b',interval:['-99','99']}];
const layout=intervalLayout(c,trace);
assert.deepEqual(layout.prediction,[340,660]);assert.equal(layout.rows.length,1);assert.deepEqual(layout.rows[0].bounds,[20,980]);
assert.deepEqual(intervalLayout({id:'a',lower:'5',upper:'5'},[]).prediction,[500,500]);
const huge='99999999999999999999999999999999999999999999999';
assert.deepEqual(intervalLayout({id:'a',lower:huge,upper:'100000000000000000000000000000000000000000000000'},[]).prediction,[20,980]);
assert.equal(cmp(fraction('-0.5'),fraction('-1/2')),0);
assert.throws(()=>fraction('1/0'));assert.throws(()=>fraction('Infinity'));
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
