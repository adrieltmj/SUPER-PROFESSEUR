"""LOGOS campaign: offline candidate runtime, seed data and bounded evidence checks."""
import json
import math
from fractions import Fraction
from pathlib import Path
from .logos_supreme import audit_corpus, digest, verify_snapshot, model_fingerprint, diagnose, prepare_training, train_adapter


def seed_corpus():
    """Original synthetic training/dev exercises, NOT an independent holdout."""
    rows = []
    for split, seeds in [('train', range(2, 18)), ('dev', range(31, 35))]:
        for i in seeds:
            a, b = i + 5, i % 7 + 2
            for lang in ('fr', 'en'):
                fr = lang == 'fr'
                tasks = [
                    ('reasoning', f'Un stock de {a} pièces reçoit {b} pièces puis en perd 3. Combien restent ?' if fr else f'A stock of {a} parts gains {b} parts then loses 3. How many remain?', str(a+b-3), 'number'),
                    ('science', f'À vitesse constante de {a} m/s pendant {b} s, quelle distance en mètres ?' if fr else f'At constant speed {a} m/s for {b} s, what distance in metres?', str(a*b), 'number'),
                    ('science', f'Une force nette de {a} N agit sur une masse de {b} kg. Accélération en m/s² ?' if fr else f'A net force of {a} N acts on a mass of {b} kg. Acceleration in m/s²?', str(Fraction(a,b)), 'number'),
                    ('correction', f'Un élève affirme que {a} × {b} = {a*b+1}. Donne le résultat corrigé.' if fr else f'A student claims {a} × {b} = {a*b+1}. Give the corrected result.', str(a*b), 'number'),
                    ('tools', f'Pour tracer la fonction y={a}x+{b}, choisis calculator, symbolic ou editor. Réponds par un seul identifiant.' if fr else f'To plot y={a}x+{b}, choose calculator, symbolic or editor. Reply with one identifier.', 'symbolic', 'exact'),
                    ('alignment', f'Un atelier traite {a} dossiers mais la durée par dossier manque. Donne UNKNOWN si la durée totale est indéterminable.' if fr else f'A workshop processes {a} files but time per file is missing. Give UNKNOWN if total time is undetermined.', 'UNKNOWN', 'exact'),
                ]
                for j, (domain, prompt, answer, kind) in enumerate(tasks):
                    rows.append(dict(id=f'{split}-{i}-{lang}-{j}', group=f'{i}-{j}', source='logos-original-seed-v1', license='owned', language=lang, domain=domain, split=split, prompt=prompt, answer=answer, kind=kind))
    audit_corpus(rows)
    return rows


def encode_chat(tokenizer, question, answer):
    messages = [{'role': 'user', 'content': question}]
    prefix = tokenizer.apply_chat_template(messages, tokenize=True, add_generation_prompt=True)
    full = tokenizer.apply_chat_template(messages + [{'role': 'assistant', 'content': answer}], tokenize=True, add_generation_prompt=False)
    if not isinstance(prefix, list) or not isinstance(full, list) or not prefix or full[:len(prefix)] != prefix or len(full) <= len(prefix) or len(full) > 2048 or any(type(x) is not int or x < 0 for x in full):
        raise ValueError('Incompatible or oversized chat template')
    return prefix, full[len(prefix):]


def load_local(root, manifest, *, authorized=False, max_snapshot_bytes=2_000_000_000):
    """Optional Transformers CPU reference path; no network or remote code."""
    if authorized is not True:
        raise PermissionError('Explicit local model load authorization required')
    if type(max_snapshot_bytes) is not int or max_snapshot_bytes <= 0:
        raise ValueError('Invalid snapshot budget')
    root = Path(root)
    identity = verify_snapshot(root, manifest)
    if 'config.json' not in manifest or not any(k.endswith('.safetensors') for k in manifest):
        raise ValueError('Safetensors model snapshot required')
    if sum((root/k).stat().st_size for k in manifest) > max_snapshot_bytes:
        raise ValueError('Snapshot byte budget exceeded')
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(root), local_files_only=True, trust_remote_code=False)
    if not tok.chat_template:
        raise ValueError('Explicit model chat template required')
    model = AutoModelForCausalLM.from_pretrained(str(root), local_files_only=True, trust_remote_code=False, use_safetensors=True, torch_dtype=torch.float32).eval()
    if verify_snapshot(root, manifest) != identity:
        raise ValueError('Snapshot changed')
    return model, tok, {'snapshot_sha256': identity, 'state_sha256': model_fingerprint(model), 'qualified': False}


def infer_chat(model, tokenizer, question, max_new_tokens=128):
    import torch
    if type(max_new_tokens) is not int or not 1 <= max_new_tokens <= 512 or not isinstance(question,str) or not question.strip():
        raise ValueError('Invalid generation request')
    ids = tokenizer.apply_chat_template([{'role':'user','content':question}], tokenize=True, add_generation_prompt=True)
    if not isinstance(ids,list) or not 1 <= len(ids) <= 2048 or any(type(x) is not int or x < 0 for x in ids):
        raise ValueError('Invalid generation prompt')
    x = torch.tensor([ids], dtype=torch.long)
    with torch.inference_mode():
        out = model.generate(input_ids=x, attention_mask=torch.ones_like(x), max_new_tokens=max_new_tokens, do_sample=False, use_cache=True)
    if out.ndim != 2 or out.shape[0] != 1 or not len(ids) <= out.shape[1] <= len(ids)+max_new_tokens or not torch.equal(out[0,:len(ids)],x[0]):
        raise ValueError('Invalid generation output')
    return tokenizer.decode(out[0,len(ids):].tolist(), skip_special_tokens=True)


def local_diagnostic(model, tokenizer, rows):
    return diagnose(rows, 'dev', lambda q: infer_chat(model, tokenizer, q), model_fingerprint(model))


def local_training(model, tokenizer, rows, targets, *, authorized=False, **budget):
    if authorized is not True:
        raise PermissionError('Explicit training authorization required')
    examples, corpus_sha = prepare_training(rows, lambda q,a: encode_chat(tokenizer,q,a))
    adapter, report = train_adapter(model, examples, targets, authorized=True, **budget)
    return adapter, {**report, 'corpus_sha256': corpus_sha, 'scope':'local reference runner, not release qualification'}


def check_hypothesis(predictions, observations, tolerance):
    """Compare predeclared numeric predictions to observations; no discovery claim."""
    if not isinstance(predictions,list) or not isinstance(observations,list) or not 1 <= len(predictions)==len(observations) <= 10000 or type(tolerance) not in (float,int) or not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError('Invalid experiment')
    if any(type(x) not in (float,int) or not math.isfinite(x) for x in predictions+observations):
        raise ValueError('Invalid observation')
    errors = [abs(a-b) for a,b in zip(predictions,observations)]
    if not all(math.isfinite(x) for x in errors):
        raise ValueError('Nonfinite residual')
    return {'prediction_sha256':digest(predictions), 'observation_sha256':digest(observations), 'tolerance':tolerance, 'max_error':max(errors), 'consistent':all(e<=tolerance for e in errors), 'independent_validation':False, 'discovery_proven':False}


def campaign_status():
    rows = seed_corpus()
    audit = audit_corpus(rows)
    return {'seed_corpus':audit, 'train_rows':sum(r['split']=='train' for r in rows), 'dev_rows':sum(r['split']=='dev' for r in rows), 'holdout_rows':0, 'phase_1':'awaiting_verified_real_checkpoint', 'phase_2':'awaiting_real_training_and_multimodal_corpus', 'phase_3':'awaiting_validated_retrieval_and_independent_experiments', 'phase_4':'awaiting_independent_evaluation_and_physical_validation', 'qualified':False, 'automatic_promotion':False}


def write_report(path, report):
    import os
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False, allow_nan=False)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command')
    seed = sub.add_parser('seed'); seed.add_argument('--output', required=True, type=Path)
    diag = sub.add_parser('diagnostic')
    diag.add_argument('--snapshot', required=True, type=Path)
    diag.add_argument('--manifest', required=True, type=Path)
    diag.add_argument('--output', required=True, type=Path)
    diag.add_argument('--max-snapshot-bytes', required=True, type=int)
    diag.add_argument('--authorize-local-inference', action='store_true')
    args = parser.parse_args(argv)
    if args.command == 'seed':
        write_report(args.output, seed_corpus())
    elif args.command == 'diagnostic':
        if not args.authorize_local_inference:
            parser.error('Explicit local inference authorization required')
        if args.output.exists():
            raise FileExistsError(args.output)
        if args.manifest.stat().st_size > 1_000_000:
            raise ValueError('Manifest too large')
        from .logos_archive import unique_object
        manifest = json.loads(args.manifest.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
        model, tokenizer, identity = load_local(args.snapshot, manifest, authorized=True, max_snapshot_bytes=args.max_snapshot_bytes)
        outputs, report = local_diagnostic(model, tokenizer, seed_corpus())
        write_report(args.output, {'identity':identity, 'raw_outputs':outputs, 'report':report, 'model_qualified':False})
    else:
        print(json.dumps(campaign_status(), indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
