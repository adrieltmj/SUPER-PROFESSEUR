import hashlib
import json
import struct
import zipfile
import pytest
from super_professeur.logos_recovery import recovery_inventory


def fixture(tmp_path, config=None, shapes=None, missing=False, extra=None):
    cfg = {'peft_type': 'LORA', 'task_type': 'CAUSAL_LM', 'r': 2,
           'target_modules': ['q_proj'], 'base_model_name_or_path': 'owner/model',
           'revision': 'a' * 40, 'lora_alpha': 4, 'lora_dropout': 0.0}
    cfg.update(config or {})
    shapes = shapes if shapes is not None else {'A': [2, 3], 'B': [4, 2]}
    header, end = {}, 0
    for side, shape in shapes.items():
        size = 4 * shape[0] * shape[1]
        header['base_model.model.layers.0.q_proj.lora_' + side + '.weight'] = {
            'dtype': 'F32', 'shape': shape, 'data_offsets': [end, end + size]}
        end += size
    h = json.dumps(header).encode()
    path = tmp_path / 'fixture.zip'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('checkpoint/adapter_config.json', json.dumps(cfg))
        if not missing:
            z.writestr('checkpoint/adapter_model.safetensors', struct.pack('<Q', len(h)) + h + bytes(end))
        if extra:
            z.writestr(*extra)
    data = path.read_bytes()
    return path, hashlib.sha256(data).hexdigest(), len(data), 1 + int(not missing) + int(extra is not None)


def test_structural_candidate(tmp_path):
    r = recovery_inventory(*fixture(tmp_path))
    c = r['candidates'][0]
    assert r['structural_candidate_count'] == 1 and c['status'] == 'structural_candidate'
    assert c['modules'] == [{'base_tensor': 'layers.0.q_proj.weight', 'expected_shape': [4, 3],
                            'adapter_dtype': 'F32', 'stored_elements': 14}]
    assert c['base_revision'] == 'a' * 40
    assert not r['model_qualified'] and not r['training_authorized'] and not r['base_weights_verified']
    assert list(tmp_path.iterdir()) == [tmp_path / 'fixture.zip']


@pytest.mark.parametrize('config,blocker', [({'revision': 'main'}, 'immutable_base_revision_missing'),
                                           ({'revision': None}, 'immutable_base_revision_missing'),
                                           ({'base_model_name_or_path': '/workspace/model'}, 'exact_base_repository_missing')])
def test_missing_identity(tmp_path, config, blocker):
    c = recovery_inventory(*fixture(tmp_path, config))['candidates'][0]
    assert blocker in c['blockers']


@pytest.mark.parametrize('config', [{'r': 3}, {'peft_type': 'OTHER'}, {'use_dora': True},
                                    {'target_modules': ['v_proj']}, {'modules_to_save': ['head']},
                                    {'rank_pattern': {'q_proj': 2}}, {'bias': 'all'}])
def test_unsupported_configs(tmp_path, config):
    c = recovery_inventory(*fixture(tmp_path, config))['candidates'][0]
    assert c['status'] == 'blocked' and c['blockers']


def test_missing_pair(tmp_path):
    c = recovery_inventory(*fixture(tmp_path, shapes={'A': [2, 3]}))['candidates'][0]
    assert 'Incomplete LoRA matrix pair' in c['blockers']


def test_wrong_rank(tmp_path):
    c = recovery_inventory(*fixture(tmp_path, shapes={'A': [2, 3], 'B': [4, 1]}))['candidates'][0]
    assert 'LoRA rank or dtype mismatch' in c['blockers']


def test_no_pickle(tmp_path):
    c = recovery_inventory(*fixture(tmp_path, missing=True, extra=('checkpoint/adapter_model.bin', b'not loaded')))['candidates'][0]
    assert c['status'] == 'blocked' and 'no pickle loading' in c['blockers'][0]


def test_bad_commitment(tmp_path):
    path, _, n, count = fixture(tmp_path)
    with pytest.raises(ValueError, match='SHA-256 mismatch'):
        recovery_inventory(path, '0' * 64, n, count)


def test_path_traversal(tmp_path):
    with pytest.raises(ValueError, match='Unsafe archive member'):
        recovery_inventory(*fixture(tmp_path, extra=('../outside', b'x')))
