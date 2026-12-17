from adriel_identity import identity


def test_public_and_legacy_names():
    data = identity()
    assert data['assistant'] == 'ADRIEL'
    assert data['nickname'] == 'Adri'
    assert data['target_model'] == 'ADRIEL 14B'
    assert data['legacy_model_name'] == 'LOGOS 14B'
    assert data['application'] == 'SUPER PROFESSEUR'


def test_no_runtime_claim_and_fresh_copy():
    data = identity()
    assert not data['model_loaded'] and not data['neural_qualification_established']
    data['assistant'] = 'other'
    assert identity()['assistant'] == 'ADRIEL'
