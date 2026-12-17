"""Strict offline LOGOS LoRA recovery inventory. Never load or activate weights."""
import argparse
import hashlib
import json
import re
import struct
import zipfile
from pathlib import Path, PurePosixPath
from .logos_archive import (ARCHIVE_SHA256, ARCHIVE_BYTES, FILE_COUNT,
                           inspect_archive, sha256, unique_object, MAX_HEADER)

REPO = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}')
REV = re.compile(r'[0-9a-f]{40}')
PAIR = re.compile(r'base_model\.model\.(.+)\.lora_([AB])\.weight')
FLOATS = {'F16', 'BF16', 'F32', 'F64'}
MAX_CONFIG = 256_000


def read_member(z, row, limit):
    if row['bytes'] > limit:
        raise ValueError('Metadata exceeds limit')
    with z.open(row['path']) as f:
        raw = f.read(limit + 1)
    if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('Member identity changed')
    return raw


def json_object(raw):
    def reject(_):
        raise ValueError('Non-finite JSON')
    obj = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject)
    if not isinstance(obj, dict):
        raise ValueError('Expected JSON object')
    return obj


def tensor_layout(z, row):
    # inspect_archive has checked all offsets, lengths and dtypes. Recheck the
    # same member digest while reading its header from this pinned archive.
    with z.open(row['path']) as f:
        prefix = f.read(8)
        if len(prefix) != 8:
            raise ValueError('Missing header')
        size = struct.unpack('<Q', prefix)[0]
        if not 2 <= size <= min(MAX_HEADER, row['bytes'] - 8):
            raise ValueError('Invalid header size')
        header = f.read(size)
        h = hashlib.sha256(prefix + header)
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
        if len(header) != size or h.hexdigest() != row['sha256']:
            raise ValueError('Tensor identity changed')
    result = json_object(header)
    result.pop('__metadata__', None)
    return result


def check_lora(config, layout):
    rank = config.get('r')
    targets = config.get('target_modules')
    if (config.get('peft_type') != 'LORA' or config.get('task_type') != 'CAUSAL_LM'
            or type(rank) is not int or not 1 <= rank <= 512
            or not isinstance(targets, list) or not 1 <= len(targets) <= 128
            or any(not isinstance(t, str) or not re.fullmatch(r'[A-Za-z0-9_.]{1,128}', t) for t in targets)
            or len(set(targets)) != len(targets)
            or config.get('bias', 'none') != 'none'
            or any(config.get(k) for k in ('rank_pattern', 'alpha_pattern', 'modules_to_save',
                                          'use_dora', 'fan_in_fan_out', 'target_parameters',
                                          'trainable_token_indices', 'layer_replication', 'use_qalora'))):
        raise ValueError('Unsupported LoRA configuration; manual review required')
    pairs = {}
    for name, entry in layout.items():
        match = PAIR.fullmatch(name)
        if not match:
            raise ValueError('Unsupported adapter tensor name')
        module, side = match.groups()
        if not any(module == t or module.endswith('.' + t) for t in targets):
            raise ValueError('Adapter tensor target not declared')
        shape = entry['shape']
        if entry['dtype'] not in FLOATS or len(shape) != 2 or min(shape) < 1:
            raise ValueError('Unsupported adapter matrix')
        pairs.setdefault(module, {})[side] = (shape, entry['dtype'])
    if not pairs:
        raise ValueError('No LoRA matrices')
    modules = []
    for name, pair in sorted(pairs.items()):
        if set(pair) != {'A', 'B'}:
            raise ValueError('Incomplete LoRA matrix pair')
        (a, ad), (b, bd) = pair['A'], pair['B']
        if a[0] != rank or b[1] != rank or ad != bd:
            raise ValueError('LoRA rank or dtype mismatch')
        modules.append({'base_tensor': name + '.weight', 'expected_shape': [b[0], a[1]],
                        'adapter_dtype': ad, 'stored_elements': rank * (a[1] + b[0])})
    return modules


def recovery_inventory(path, expected_sha256=ARCHIVE_SHA256, expected_bytes=ARCHIVE_BYTES,
                       expected_files=FILE_COUNT):
    inv = inspect_archive(path, expected_sha256, expected_bytes, expected_files)
    files = {r['path']: r for r in inv['files']}
    candidates = []
    with Path(path).open('rb') as raw:
        if sha256(raw) != inv['archive_sha256']:
            raise ValueError('Archive identity changed')
        raw.seek(0)
        with zipfile.ZipFile(raw) as z:
            for name in sorted(files):
                p = PurePosixPath(name)
                if p.name != 'adapter_config.json':
                    continue
                weight = str(p.parent / 'adapter_model.safetensors')
                row = {'directory': str(p.parent), 'config_sha256': files[name]['sha256'],
                       'status': 'blocked', 'blockers': [], 'automatic_promotion': False}
                try:
                    cfg = json_object(read_member(z, files[name], MAX_CONFIG))
                    base, revision = cfg.get('base_model_name_or_path'), cfg.get('revision')
                    row['base_model'] = base if isinstance(base, str) and REPO.fullmatch(base) else None
                    row['base_revision'] = revision if isinstance(revision, str) and REV.fullmatch(revision) else None
                    if weight not in files:
                        raise ValueError('Missing standard safetensors adapter; no pickle loading')
                    row['adapter_sha256'] = files[weight]['sha256']
                    modules = check_lora(cfg, tensor_layout(z, files[weight]))
                    row['modules'] = modules
                    row['adapter_elements'] = sum(m['stored_elements'] for m in modules)
                    row['status'] = 'structural_candidate'
                    if row['base_model'] is None:
                        row['blockers'].append('exact_base_repository_missing')
                    if row['base_revision'] is None:
                        row['blockers'].append('immutable_base_revision_missing')
                    row['blockers'].extend(['base_weights_and_shapes_unverified',
                                            'tokenizer_compatibility_unverified', 'live_inference_unverified'])
                except (ValueError, KeyError, TypeError, UnicodeError, RecursionError) as exc:
                    row['blockers'].append(str(exc)[:200])
                candidates.append(row)
    return {'format': 'logos-recovery-v1', 'archive_sha256': inv['archive_sha256'],
            'archive_integrity_verified': True, 'candidate_count': len(candidates),
            'structural_candidate_count': sum(c['status'] == 'structural_candidate' for c in candidates),
            'candidates': candidates, 'base_weights_verified': False,
            'model_qualified': False, 'training_authorized': False, 'automatic_promotion': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    result = recovery_inventory(args.archive)
    # Create a new private report; never overwrite existing evidence.
    import os
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False, allow_nan=False)
    print(json.dumps({k: v for k, v in result.items() if k != 'candidates'}, indent=2))


if __name__ == '__main__':
    main()
