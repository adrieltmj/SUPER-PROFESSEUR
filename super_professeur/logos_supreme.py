"""Offline, fail-closed LOGOS experiment primitives; no automatic promotion."""
import hashlib
import json
import math
import re
import time
import unicodedata
from collections import defaultdict
from contextlib import contextmanager
from fractions import Fraction
from pathlib import Path

DOMAINS = ('knowledge', 'reasoning', 'science', 'pedagogy', 'multimodal', 'tools', 'correction', 'alignment')
SPLITS = ('train', 'dev', 'holdout')
LANGUAGES = ('fr', 'en')
LICENSES = ('CC0-1.0', 'CC-BY-4.0', 'MIT', 'Apache-2.0', 'owned')
TARGETS = dict(zip(DOMAINS, (.90, .90, .90, .95, .90, .98, .90, .95)))
HEX = re.compile(r'[0-9a-f]{64}')


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def norm(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def audit_corpus(rows):
    """Exact leakage checks, declared provenance; not semantic or legal verification."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 100000:
        raise ValueError('Invalid corpus size')
    fields = {'id', 'group', 'source', 'license', 'language', 'domain', 'split', 'prompt', 'answer', 'kind'}
    ids, prompts, groups, sources, counts = set(), set(), {}, defaultdict(set), defaultdict(int)
    for r in rows:
        if not isinstance(r, dict) or set(r) != fields or any(not isinstance(v, str) or not v.strip() or len(v) > 16000 for v in r.values()):
            raise ValueError('Invalid row')
        if r['license'] not in LICENSES or r['domain'] not in DOMAINS or r['split'] not in SPLITS or r['language'] not in LANGUAGES or r['kind'] not in ('exact', 'number'):
            raise ValueError('Unsupported row metadata')
        if r['id'] in ids or norm(r['prompt']) in prompts:
            raise ValueError('Duplicate id or normalized prompt')
        if groups.setdefault(r['group'], r['split']) != r['split']:
            raise ValueError('Group leakage')
        ids.add(r['id']); prompts.add(norm(r['prompt'])); sources[r['source']].add(r['split'])
        counts[(r['split'], r['domain'], r['language'])] += 1
        if r['kind'] == 'number':
            numeric(r['answer'])
    if any('holdout' in ss and len(ss) > 1 for ss in sources.values()):
        raise ValueError('Holdout source overlap')
    return {'sha256': digest(rows), 'rows': len(rows), 'coverage': {'/'.join(k): v for k,v in sorted(counts.items())},
            'semantic_independence_verified': False, 'licenses_verified': False}


def numeric(text):
    if not isinstance(text, str) or len(text) > 100 or not re.fullmatch(r'[+-]?(?:[0-9]+(?:[.,][0-9]+)?|[0-9]+/[1-9][0-9]*)', text.strip()):
        raise ValueError('Not a bounded numeric answer')
    return Fraction(text.strip().replace(',', '.'))


def correct(row, output):
    if not isinstance(output, str) or len(output) > 16000:
        return False
    try:
        return numeric(output) == numeric(row['answer']) if row['kind'] == 'number' else norm(output) == norm(row['answer'])
    except ValueError:
        return False


def grade(rows, split, outputs, model_sha):
    """Recompute scores from raw outputs; a report alone does not authenticate inference."""
    audit = audit_corpus(rows)
    if split not in ('dev', 'holdout') or not isinstance(model_sha, str) or not HEX.fullmatch(model_sha):
        raise ValueError('Invalid evaluation identity')
    selected = [r for r in rows if r['split'] == split]
    if not selected or not isinstance(outputs, dict) or set(outputs) != {r['id'] for r in selected}:
        raise ValueError('Incomplete evaluation')
    if any(not isinstance(v, str) or len(v) > 16000 for v in outputs.values()):
        raise ValueError('Invalid raw output')
    counts = defaultdict(lambda: [0, 0]); outcomes = {}
    for r in selected:
        ok = correct(r, outputs[r['id']]); outcomes[r['id']] = ok
        cell = counts[r['domain'] + '/' + r['language']]; cell[0] += int(ok); cell[1] += 1
    return {'corpus_sha256': audit['sha256'], 'split': split, 'model_sha256': model_sha, 'outcomes': outcomes,
            'cells': dict(counts), 'correct': sum(outcomes.values()), 'total': len(selected), 'outputs_sha256': digest(outputs)}


def select(rows, candidates):
    """Only development observations; refuse ties and protected regressions."""
    if not isinstance(candidates, dict) or len(candidates) < 2:
        raise ValueError('Need at least two candidates')
    reports = [grade(rows, 'dev', outputs, model) for model, outputs in candidates.items()]
    winners = [a for a in reports if all(a is b or (a['correct'] > b['correct'] and all(not ok or a['outcomes'][k] for k,ok in b['outcomes'].items())) for b in reports)]
    return {'selected': winners[0]['model_sha256'] if len(winners) == 1 else None, 'reports': reports,
            'automatic_promotion': False}


def qualify(rows, baseline_sha, baseline, candidate_sha, candidate, min_per_cell=20):
    """Blind objective subset only. Never a general model certification."""
    if type(min_per_cell) is not int or min_per_cell < 1 or baseline_sha == candidate_sha:
        raise ValueError('Invalid qualification comparison')
    a = grade(rows, 'holdout', baseline, baseline_sha); b = grade(rows, 'holdout', candidate, candidate_sha)
    cells = {d+'/'+l for d in DOMAINS for l in LANGUAGES}
    losses = sorted(k for k,v in a['outcomes'].items() if v and not b['outcomes'][k])
    deficits = sorted(k for k in cells if k not in b['cells'] or b['cells'][k][1] < min_per_cell or b['cells'][k][0]/b['cells'][k][1] < TARGETS[k.split('/')[0]])
    passed = not losses and not deficits and b['correct'] > a['correct']
    return {'objective_gate_passed': passed, 'protected_losses': losses, 'deficient_cells': deficits,
            'baseline': a, 'candidate': b, 'independent_review_required': True, 'model_qualified': False,
            'automatic_promotion': False}


def verify_snapshot(root, expected_files):
    """Hash all regular local files against an externally trusted manifest."""
    root = Path(root)
    if not root.is_dir() or root.is_symlink() or not isinstance(expected_files, dict) or not expected_files:
        raise ValueError('Invalid snapshot')
    actual = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise ValueError('Unsafe snapshot entry')
        if p.is_dir():
            continue
        name = p.relative_to(root).as_posix()
        if name not in expected_files or not isinstance(expected_files[name], str) or not HEX.fullmatch(expected_files[name]):
            raise ValueError('Unexpected file or invalid commitment')
        h = hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda: f.read(1024*1024), b''):
                h.update(chunk)
        actual[name] = h.hexdigest()
    if actual != expected_files:
        raise ValueError('Snapshot mismatch')
    return digest(actual)


def model_fingerprint(model):
    """Hash CPU FP32 state, including buffers; not external provenance."""
    import torch
    h = hashlib.sha256()
    for name,p in sorted(model.state_dict().items()):
        if p.device.type != "cpu" or p.layout != torch.strided:
            raise ValueError("Unsupported model state")
        h.update(name.encode()+b"\0"+str(p.dtype).encode()+b"\0"+str(tuple(p.shape)).encode()+b"\0")
        h.update(p.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes())
    return h.hexdigest()


def train_adapter(model, examples, target_names, *, authorized=False, steps=8, rank=4, lr=.01, seconds=30):
    """Actual bounded CPU LoRA on a caller-supplied causal torch model.

    Examples are (prompt_token_ids, answer_token_ids) from TRAIN only. No
    loading, remote execution or model selection. Use an isolated process
    with an outer hard timeout; the cooperative timeout cannot preempt a step.
    """
    if authorized is not True:
        raise PermissionError('Explicit training authorization required')
    if type(steps) is not int or not 1 <= steps <= 10000 or type(rank) is not int or not 1 <= rank <= 64 or not math.isfinite(lr) or not 0 < lr <= .1 or not math.isfinite(seconds) or not 0 < seconds <= 86400:
        raise ValueError('Invalid training budget')
    import torch
    from torch import nn
    import torch.nn.functional as F
    if not examples or len(examples) > 100000 or not target_names or len(set(target_names)) != len(target_names):
        raise ValueError('Invalid examples or target modules')
    for prompt, answer in examples:
        if not prompt or not answer or len(prompt)+len(answer)>2048 or any(type(t) is not int or t<0 for t in [*prompt,*answer]):
            raise ValueError('Invalid token example')
    modules = dict(model.named_modules()); original = dict(model.named_parameters())
    if any(p.device.type != 'cpu' or p.dtype != torch.float32 for p in original.values()):
        raise ValueError('CPU FP32 reference runner only')
    for name in target_names:
        if name not in modules or type(modules[name]) is not nn.Linear or not name or rank > min(modules[name].in_features, modules[name].out_features):
            raise ValueError('Invalid linear target')
    if any(a.startswith(b+'.') or b.startswith(a+'.') for i,a in enumerate(target_names) for b in target_names[i+1:]):
        raise ValueError('Nested targets')
    before = model_fingerprint(model); flags = {n:p.requires_grad for n,p in original.items()}; modes = [(m,m.training) for m in model.modules()]
    for p in original.values(): p.requires_grad_(False)
    class LoRA(nn.Module):
        def __init__(self, base):
            super().__init__(); self.base = base
            self.A = nn.Parameter(torch.empty(rank, base.in_features)); nn.init.kaiming_uniform_(self.A, a=math.sqrt(5))
            self.B = nn.Parameter(torch.zeros(base.out_features, rank))
        def forward(self, x):
            return self.base(x)+F.linear(F.linear(x,self.A),self.B)
    installed = {}; losses = []; start = time.monotonic()
    try:
        for name in target_names:
            parent, _, leaf = name.rpartition('.'); owner = modules[parent]; layer = LoRA(modules[name]); setattr(owner,leaf,layer); installed[name]=(owner,leaf,layer)
        params = [p for _,_,layer in installed.values() for p in (layer.A,layer.B)]
        optimizer = torch.optim.AdamW(params, lr=lr); model.eval()
        for i in range(steps):
            if time.monotonic()-start >= seconds: raise TimeoutError('Training budget reached')
            prompt, answer = examples[i % len(examples)]; x = torch.tensor([[*prompt,*answer]], dtype=torch.long)
            optimizer.zero_grad(set_to_none=True); out = model(x[:,:-1]); logits = out.logits if hasattr(out,'logits') else out
            loss = F.cross_entropy(logits[:,len(prompt)-1:,:].reshape(-1,logits.shape[-1]), x[:,len(prompt):].reshape(-1))
            if not torch.isfinite(loss): raise ValueError('Nonfinite loss')
            loss.backward(); torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True); optimizer.step()
            if any(not torch.isfinite(p).all() for p in params): raise ValueError('Nonfinite adapter')
            losses.append(float(loss.detach()))
        if time.monotonic()-start >= seconds: raise TimeoutError('Training budget reached')
        adapter = {name+'.'+side:getattr(layer,side).detach().clone() for name,(_,_,layer) in installed.items() for side in ('A','B')}
        for name,(owner,leaf,_) in installed.items(): setattr(owner,leaf,modules[name])
        if model_fingerprint(model)!=before: raise RuntimeError('Frozen base changed')
        return adapter, {'base_sha256':before,'steps':len(losses),'losses':losses,'trainable_parameters':sum(p.numel() for p in params), 'scale':1.0,'model_qualified':False}
    finally:
        for name,(owner,leaf,_) in installed.items(): setattr(owner,leaf,modules[name])
        for n,p in original.items(): p.requires_grad_(flags[n])
        for m,mode in modes: m.training=mode


def prepare_training(rows, encode):
    """Encode only the train partition; encode(prompt,answer) is supplied locally."""
    audit = audit_corpus(rows)
    examples = [encode(r['prompt'],r['answer']) for r in rows if r['split']=='train']
    if not examples:
        raise ValueError('Missing training partition')
    return examples, audit['sha256']


def diagnose(rows, split, infer, model_sha, *, holdout_authorized=False):
    """Pass questions only to caller inference; return raw, unmodified responses."""
    audit_corpus(rows)
    if split not in ('dev','holdout') or (split=='holdout' and holdout_authorized is not True):
        raise PermissionError('Holdout requires separate approval')
    if not isinstance(model_sha,str) or not HEX.fullmatch(model_sha):
        raise ValueError('Invalid model identity')
    outputs = {r['id']:infer(r['prompt']) for r in rows if r['split']==split}
    return outputs, grade(rows,split,outputs,model_sha)


@contextmanager
def applied_adapter(model, adapter, base_sha):
    """Temporarily attach an adapter with the exact trained base identity."""
    import torch
    from torch import nn
    import torch.nn.functional as F
    if model_fingerprint(model)!=base_sha or not isinstance(adapter,dict) or not adapter:
        raise ValueError('Wrong base or empty adapter')
    names = {k.rsplit('.',1)[0] for k in adapter if isinstance(k,str) and k.endswith(('.A','.B'))}
    if set(adapter)!={n+'.'+s for n in names for s in ('A','B')}:
        raise ValueError('Incomplete adapter')
    modules=dict(model.named_modules()); pairs=[]
    for n in sorted(names):
        a,b=adapter[n+'.A'],adapter[n+'.B']; base=modules.get(n)
        if type(base) is not nn.Linear or not n or not isinstance(a,torch.Tensor) or not isinstance(b,torch.Tensor) or a.ndim!=2 or b.ndim!=2 or not 1<=a.shape[0]<=64 or a.shape[1]!=base.in_features or b.shape!=(base.out_features,a.shape[0]) or any(p.dtype!=torch.float32 or p.device.type!='cpu' or not torch.isfinite(p).all() for p in (a,b)):
            raise ValueError('Adapter shape, dtype or values invalid')
        owner,_,leaf=n.rpartition('.'); pairs.append((modules[owner],leaf,base,a,b))
    class Layer(nn.Module):
        def __init__(self, base,a,b):
            super().__init__(); self.base=base; self.register_buffer('A',a.detach().clone());self.register_buffer('B',b.detach().clone())
        def forward(self,x): return self.base(x)+F.linear(F.linear(x,self.A),self.B)
    try:
        for owner,leaf,base,a,b in pairs: setattr(owner,leaf,Layer(base,a,b))
        yield model
    finally:
        for owner,leaf,base,_,_ in pairs: setattr(owner,leaf,base)
