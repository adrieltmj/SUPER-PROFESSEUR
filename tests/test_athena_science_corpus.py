import json
from fractions import Fraction as F
import pytest
from athena_science_corpus import FAMILIES, generate, manifest, export
from logos_code_execution_policy import sha


def test_counts_and_split():
    rows=generate(); m=manifest(rows)
    assert m['total']==360
    assert [len(rows[s]) for s in rows]==[216,72,72]
    groups=[{r['family'] for r in v} for v in rows.values()]
    assert [len(g) for g in groups]==[18,6,6]
    assert not (groups[0]&groups[1] or groups[0]&groups[2] or groups[1]&groups[2])
    for v in rows.values():
        assert len({r['discipline'] for r in v})==6
    assert not m['independent_reviewed'] and not m['training_authorized']


def test_integrity():
    rows=generate(); all_rows=[r for v in rows.values() for r in v]
    assert len({r['prompt_sha256'] for r in all_rows})==360
    assert len({r['id'] for r in all_rows})==360
    for r in all_rows:
        assert r['id']==sha({k:v for k,v in r.items() if k!='id'})
        assert r['prompt_sha256']==sha(r['prompt'])
        assert str(F(r['expected']))==r['expected']
    assert rows==generate()


@pytest.mark.parametrize('family,expected',[
    ('arithmetic_series',26),('determinant',5),('integral_linear',9),('cubic_derivative',54),('geometric_series',14),
    ('kinetic_energy',9),('series_resistance',5),('pressure',F(2,3)),('momentum',6),('buoyancy',20),
    ('amount_substance',F(2,3)),('reaction_yield',F(100,3)),('mole_fraction',F(2,5)),('molality',F(2,3)),('ideal_gas_pressure',F(2,3)),
    ('population_density',F(200,3)),('magnification',F(2000,3)),('growth_rate',F(1,2)),('allele_frequency',F(7,18)),('doubling_population',16),
    ('light_travel',F(20,3)),('orbital_speed',F(2,3)),('redshift',F(3,200)),('angular_rate',F(2,3)),('small_angle',6),
    ('weighted_mean',F(5,2)),('sample_variance',F(1,2)),('independent_events',F(3,5000)),('conditional_probability',F(2,5)),('two_point_expectation',F(197,50)),
])
def test_reference(family,expected):
    oracle=next(r[-1] for r in FAMILIES if r[3]==family)
    assert oracle(2,3,4)==expected


def test_tampering():
    rows=generate(); rows['train'][0]['answer']='bad'
    with pytest.raises(ValueError): manifest(rows)


def test_export(tmp_path):
    p=tmp_path/'corpus'; summary=export(p)
    assert json.loads((p/'manifest.json').read_text())==summary
    assert [json.loads(x) for x in (p/'train.jsonl').read_text().splitlines()]==generate()['train']
    with pytest.raises(FileExistsError): export(p)
