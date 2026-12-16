from html.parser import HTMLParser
import shutil
import subprocess
import pytest
from super_professeur.sapiens_v7_studio import HTML, STYLE, SCRIPT


class Shell(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.panels=[]; self.tools=[]
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if 'data-panel' in a:self.panels.append(a['data-panel'])
        if 'data-tool' in a:self.tools.append(a['id'])


def test_shell_integrity_and_responsive_rules():
    p=Shell();p.feed(HTML)
    assert len(p.ids)==len(set(p.ids))
    assert sorted(p.panels)==sorted(p.tools)
    assert 'compatibility' in p.ids and '<noscript>' in HTML
    assert '@media(max-width:360px)' in STYLE and 'touch-action:manipulation' in STYLE
    assert 'Object.hasOwn(' not in SCRIPT
    assert 'updateSelection();updateCompatibility()' in SCRIPT


@pytest.mark.skipif(not shutil.which('node'), reason='Node.js unavailable')
def test_capability_fallback():
    funcs=SCRIPT[SCRIPT.index('function browserSupport('):SCRIPT.index('function updateCompatibility(')]
    checks=r'''
const assert=require('node:assert/strict');
assert.deepEqual(browserSupport({}),{archive:false,animation:false});
assert.deepEqual(browserSupport({cryptoHash:true,encoder:true,files:true,animation:false}),{archive:true,animation:false});
assert.deepEqual(browserSupport({cryptoHash:false,encoder:true,files:true,animation:true}),{archive:false,animation:true});
assert.deepEqual(browserSupport({cryptoHash:true,encoder:true,files:false,animation:true}),{archive:false,animation:true});
'''
    subprocess.run(['node','-e',funcs+checks],check=True,timeout=10)
    subprocess.run(['node','--check'],input=SCRIPT,text=True,check=True,timeout=10)
