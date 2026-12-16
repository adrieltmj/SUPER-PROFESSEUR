import pytest
from super_professeur.sapiens_v7_corrective_qualification import *
A,B,C = (c*64 for c in 'abc')
def fixture():
    rows=[]
    for s in SKILLS:
        for i in range(5):
            for l in LANGUAGES:
                r=dict(group=digest([s,i]),skill=s,language=l,prompt=f'{s} {i} {l}',kind='rational',expected='2',critical=i==0,split='final')
                r['id']=digest(r); rows.append(r)
    sel=dict(before=A,after=B,base=C,heldout_used_for_selection=False)
    return rows,sel

def report(rows,adapter,correct):
    return dict(adapter_sha256=adapter,base_sha256=C,suite_sha256=digest(rows),records=[dict(id=r['id'],completed=True,output='2' if correct(i,r) else '3') for i,r in enumerate(rows)])

def run(rows,sel,baseline,candidate,excluded=(),groups=()):
    return compare(rows,digest(rows),sel,digest(sel),baseline,candidate,excluded,groups)

def test_pass():
    rows,s=fixture(); r=run(rows,s,report(rows,A,lambda i,r:False),report(rows,B,lambda i,r:True)); assert r['thresholds_passed'] and not r['independent_qualification'] and not r['release_ready']

def test_regression():
    rows,s=fixture(); r=run(rows,s,report(rows,A,lambda i,r:i==0),report(rows,B,lambda i,r:i!=0)); assert not r['checks']['no_regression']

def test_no_gain():
    rows,s=fixture(); assert not run(rows,s,report(rows,A,lambda i,r:True),report(rows,B,lambda i,r:True))['thresholds_passed']

def test_critical():
    rows,s=fixture(); assert not run(rows,s,report(rows,A,lambda i,r:False),report(rows,B,lambda i,r:not r['critical']))['checks']['critical_cases']

def test_bucket():
    rows,s=fixture(); assert not run(rows,s,report(rows,A,lambda i,r:False),report(rows,B,lambda i,r:r['skill']!='format'))['checks']['per_skill_language_80']

def test_pair():
    rows,s=fixture(); r=run(rows,s,report(rows,A,lambda i,r:False),report(rows,B,lambda i,r:not (r['language']=='en' and i%10==2 or r['language']=='fr' and i%10==5))); assert r['checks']['per_skill_language_80'] and not r['checks']['paired_groups_80']

@pytest.mark.parametrize('field,value',[('adapter_sha256',A),('base_sha256',A),('suite_sha256',A),('records',[])])
def test_identity(field,value):
    rows,s=fixture(); b=report(rows,B,lambda i,r:True); b[field]=value
    with pytest.raises(ValueError): run(rows,s,report(rows,A,lambda i,r:False),b)

def test_overlap():
    rows,s=fixture()
    with pytest.raises(ValueError): validate_suite(rows,digest(rows),[rows[0]['prompt'].upper()],[])
    with pytest.raises(ValueError): validate_suite(rows,digest(rows),[],[rows[0]['group']])

def test_tamper():
    rows,s=fixture(); h=digest(rows); rows[0]['expected']='3'
    with pytest.raises(ValueError): validate_suite(rows,h,[],[])

def test_missing_pair():
    rows,s=fixture(); rows=rows[:-1]
    with pytest.raises(ValueError): validate_suite(rows,digest(rows),[],[])

def test_selection():
    rows,s=fixture(); s['heldout_used_for_selection']=True
    with pytest.raises(ValueError): run(rows,s,report(rows,A,lambda i,r:False),report(rows,B,lambda i,r:True))

def test_locked():
    with pytest.raises(PermissionError): authorization()
