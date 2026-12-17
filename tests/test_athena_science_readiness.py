import pytest
from athena_science_readiness import readiness, check_export, preflight_external, KINDS
from athena_science_corpus import export, generate
from athena_science_evaluation import exam
from athena_fundamental_advanced import coverage
from logos_code_execution_policy import sha


def plan():
    # Synthetic placeholders test only the schema and coverage gate.
    return [{'target':t,'kind':k,'prompt':f'Fixture {t} {k} {i}', 'rubric_sha256':sha([t,k,i])}
            for t in coverage()['targets_with_example'] for k in KINDS for i in range(10)]


def test_readiness(tmp_path):
    p=tmp_path/'corpus'; export(p); r=readiness(p)
    assert r['identity']['assistant']=='ADRIEL' and r['illustrative_targets']==36
    assert r['virtual_labs']==6 and sum(r['diagnostic_tasks'].values())==18
    assert r['minimum_external_tasks']==1080 and r['software_assets_checked']
    assert not r['neural_qualified'] and not r['training_authorized']
    assert r['report_sha256']==sha({k:v for k,v in r.items() if k!='report_sha256'})


@pytest.mark.parametrize('name',['train.jsonl','validation.jsonl','holdout.jsonl','manifest.json'])
def test_tamper(tmp_path,name):
    p=tmp_path/'corpus'; export(p); (p/name).write_bytes(b'{}')
    with pytest.raises(ValueError): check_export(p)


def test_plan():
    r=preflight_external(plan(),model='a'*64)
    assert r['tasks']==1080 and r['targets']==36 and len(r['manifest'])==1080
    assert r['manifest_sha256']==sha(r['manifest']) and not r['qualified']


@pytest.mark.parametrize('fault',['duplicate','train','holdout','diagnostic','coverage','rubric','target','kind'])
def test_plan_rejected(fault):
    p=plan()
    if fault=='duplicate': p[1]['prompt']='  '+p[0]['prompt'].upper()+'  '
    if fault=='train': p[0]['prompt']=generate()['train'][0]['prompt']
    if fault=='holdout': p[0]['prompt']=generate()['holdout'][0]['prompt']
    if fault=='diagnostic': p[0]['prompt']=exam()['tasks'][0]['question']
    if fault=='coverage': p[0]['kind']=KINDS[1]
    if fault=='rubric': p[0]['rubric_sha256']='bad'
    if fault=='target': p[0]['target']='medicine:1'
    if fault=='kind': p[0]['kind']='unknown'
    with pytest.raises(ValueError): preflight_external(p,model='a'*64)
