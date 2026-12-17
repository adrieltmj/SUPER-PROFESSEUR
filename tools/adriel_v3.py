"""Build candidate SFT records and test LoRA recovery. No paid compute or 14B training."""
import argparse
import hashlib
import json
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path
from .athena_adriel import questions, generate, TARGETS

BASE = 'Qwen/Qwen3-14B'
FILES = ('adapter_config.json','adapter_model.safetensors','run.json')


def digest(path):
    with path.open('rb') as stream:
        h = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
        return h.hexdigest()


def fingerprint(prompt):
    s = unicodedata.normalize('NFKC', prompt).casefold()
    return ' '.join(re.sub(r'\d+', '#', s).split())


def build(out):
    corpus = generate()
    excluded = {fingerprint(r['prompt']) for k in ('validation','holdout') for r in corpus[k]}
    rows, seen, targets = [], set(), set()
    for p, answer, note in questions():
        q = p['question'].strip()
        if fingerprint(q) in excluded or q in seen:
            raise ValueError('Duplicate or reserved question: '+p['target'])
        seen.add(q)
        targets.add(p['target'])
        if p['options']:
            q += '\nChoix possibles : ' + ' / '.join(p['options'])
        if p['unit']:
            q += '\nUnité attendue : ' + p['unit']
        solution = (answer+' '+p['unit']).strip()
        reply = note if 'Résultat :' in note else solution+'\n'+note
        rows.append(dict(id=p['id'],target=p['target'],messages=[
            dict(role='system',content='Tu es ADRIEL, professeur IA. Explique en français la méthode et le résultat.'),
            dict(role='user',content=q),dict(role='assistant',content=reply)]))
    if targets != set(TARGETS) or len(targets)!=216 or len(rows)!=246:
        raise ValueError('Curriculum changed. Review required.')
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    file = out/'candidate.jsonl'
    file.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf8')
    info = dict(base=BASE,examples=len(rows),targets=len(targets),
                disciplines=len({t.split(':')[0] for t in targets}),
                excluded={k:len(corpus[k]) for k in ('validation','holdout')},
                sha256=digest(file),semantic_review=False,training_started=False)
    (out/'manifest.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    return info


def verify(folder, pinned):
    manifest = folder/'sha256.json'
    if manifest.is_symlink() or digest(manifest)!=pinned:
        raise ValueError('Manifest mismatch')
    checks = json.loads(manifest.read_text(encoding='utf8'))
    if set(checks)!=set(FILES):
        raise ValueError('Incomplete manifest')
    for name in FILES:
        p = folder/name
        if p.is_symlink() or not p.is_file() or not p.stat().st_size or digest(p)!=checks[name]:
            raise ValueError('Corrupt file '+name)
    return json.loads((folder/'run.json').read_text(encoding='utf8'))


def snapshot(model, folder, metadata):
    folder.mkdir(mode=0o700,exist_ok=False)
    model.save_pretrained(folder,safe_serialization=True,save_embedding_layers=False)
    (folder/'run.json').write_text(json.dumps(metadata,sort_keys=True),encoding='utf8')
    hashes = {name:digest(folder/name) for name in FILES}
    path = folder/'sha256.json'
    path.write_text(json.dumps(hashes,sort_keys=True),encoding='utf8')
    pin = digest(path)
    verify(folder,pin)
    return pin


def replicate(src, dest, pin, *, simulation=False):
    verify(src,pin)
    if not simulation and src.stat().st_dev==dest.parent.stat().st_dev:
        raise ValueError('Destination must be on separate storage')
    dest.mkdir(mode=0o700,exist_ok=False)
    for name in (*FILES,'sha256.json'):
        with (src/name).open('rb') as original, (dest/name).open('xb') as copy:
            shutil.copyfileobj(original,copy)
            copy.flush()
            os.fsync(copy.fileno())
    verify(dest,pin)
    return pin


def smoke():
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM
    from peft import LoraConfig, PeftModel, get_peft_model
    torch.set_num_threads(1)
    torch.manual_seed(17)
    cfg = Qwen3Config(vocab_size=128, hidden_size=32, intermediate_size=64,
                      num_hidden_layers=2,num_attention_heads=4,num_key_value_heads=2,
                      head_dim=8,max_position_embeddings=64,tie_word_embeddings=False)
    base = Qwen3ForCausalLM(cfg)
    weights = {k:v.detach().clone() for k,v in base.state_dict().items()}
    model = get_peft_model(base,LoraConfig(r=4,lora_alpha=8,target_modules=['q_proj','v_proj'],
                                           task_type='CAUSAL_LM'))
    tokens = torch.tensor([[1,5,3,7,11,13,2]])
    labels = tokens.clone()
    labels[:,:4] = -100
    model.eval()
    before = model(tokens).logits.detach()
    model.train()
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=0.005)
    loss = model(tokens,labels=labels).loss
    loss.backward()
    optimizer.step()
    model.eval()
    after = model(tokens).logits.detach()
    if not torch.isfinite(after).all() or torch.equal(before,after):
        raise RuntimeError('Synthetic update failed')
    with tempfile.TemporaryDirectory() as d:
        src, dest = Path(d)/'source',Path(d)/'backup'
        pin = snapshot(model,src,dict(base='synthetic-mini',steps=1))
        replicate(src,dest,pin,simulation=True)
        shutil.rmtree(src)
        clean = Qwen3ForCausalLM(cfg)
        clean.load_state_dict(weights)
        restored = PeftModel.from_pretrained(clean,dest,local_files_only=True).eval()
        torch.testing.assert_close(restored(tokens).logits.detach(),after,rtol=0,atol=0)
        with (dest/'adapter_model.safetensors').open('ab') as stream:
            stream.write(b'!')
        try:
            verify(dest,pin)
        except ValueError:
            return dict(model='miniature aléatoire',steps=1,identical_logits=True,
                        corruption_detected=True,external_storage_tested=False)
        raise RuntimeError('Corruption went undetected')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--prepare',type=Path)
    mode.add_argument('--smoke',action='store_true')
    mode.add_argument('--verify',nargs=2,metavar=('DIR','SHA256'))
    mode.add_argument('--copy',nargs=3,metavar=('SOURCE','DEST','SHA256'))
    args = parser.parse_args()
    if args.prepare:
        result = build(args.prepare)
    elif args.verify:
        result = verify(Path(args.verify[0]),args.verify[1])
    elif args.copy:
        result = replicate(Path(args.copy[0]),Path(args.copy[1]),args.copy[2])
    else:
        result = smoke()
    print(json.dumps(result,ensure_ascii=False,indent=2))
