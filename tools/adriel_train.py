"""One-pass Qwen3 LoRA pilot. No cloud calls or automatic restart."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import re
import tempfile
import time
import torch
from peft import LoraConfig, get_peft_model, get_peft_model_state_dict, set_peft_model_state_dict
from transformers import AutoModelForCausalLM, AutoTokenizer
from .adriel_v3 import BASE, digest
from .athena_adriel import generate

DATA = '25c03d4f1a235691a94dcd5d3f75c7e4781c04e4f194845cf4ef3566cce09d3c'
FILES = ('adapter_model.safetensors','adapter_config.json','state.pt','progress.json')
SEED = 314


def corpus(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=DATA:
        raise ValueError('Unapproved dataset checksum')
    rows = [json.loads(line)['messages'] for line in raw.splitlines()]
    random.Random(SEED).shuffle(rows)
    validation = [[rows[0][0],dict(role='user',content=r['prompt']),
                   dict(role='assistant',content=r['answer'])] for r in generate()['validation']]
    return rows, validation


def encode(tok, messages):
    prompt = tok.apply_chat_template(messages[:-1], tokenize=True,
                                     add_generation_prompt=True, enable_thinking=False)
    target = tok.encode(messages[-1]['content'],add_special_tokens=False)
    if not target or tok.eos_token_id is None or len(prompt)+len(target)+1>2048:
        raise ValueError('Empty or oversized example')
    target.append(tok.eos_token_id)
    return prompt+target, [-100]*len(prompt)+target


def checkpoint(root, model, opt, metadata):
    dest = root/f"step-{metadata['step']:04d}"
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=root) as d:
        tmp = Path(d)
        model.save_pretrained(tmp,safe_serialization=True,save_embedding_layers=False)
        torch.save(dict(optimizer=opt.state_dict(),cpu=torch.get_rng_state(),
                        cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else []),
                   tmp/'state.pt')
        (tmp/'progress.json').write_text(json.dumps(metadata,sort_keys=True,allow_nan=False))
        pins = {name:digest(tmp/name) for name in FILES}
        (tmp/'checks.json').write_text(json.dumps(pins,sort_keys=True))
        for name in (*FILES,'checks.json'):
            with (tmp/name).open('rb') as f:
                os.fsync(f.fileno())
        pin = digest(tmp/'checks.json')
        tmp.rename(dest)
    verify(dest,pin)
    print(json.dumps(dict(checkpoint=str(dest),sha256=pin,step=metadata['step'])),flush=True)
    return dest,pin


def verify(folder,pin):
    if digest(folder/'checks.json')!=pin:
        raise ValueError('Manifest mismatch')
    hashes=json.loads((folder/'checks.json').read_text())
    if set(hashes)!=set(FILES) or any(digest(folder/k)!=hashes[k] for k in FILES):
        raise ValueError('Damaged checkpoint')
    return json.loads((folder/'progress.json').read_text())


def tune(base, train, valid, root, identity, steps, interval, deadline, resume=None):
    from safetensors.torch import load_file
    if not 1<=steps<=len(train) or not 1<=interval<=10 or not valid:
        raise ValueError('Invalid bounds')
    def guard():
        if time.time()>=deadline:
            raise TimeoutError('Local training deadline reached')
    guard()
    torch.manual_seed(SEED)
    model=get_peft_model(base,LoraConfig(r=8,lora_alpha=16,lora_dropout=0.0,
                                        task_type='CAUSAL_LM',target_modules=['q_proj','v_proj']))
    params=[p for p in model.parameters() if p.requires_grad]
    opt=torch.optim.AdamW(params,lr=5e-5)
    start=0
    signature=dict(identity=identity,seed=SEED,data=DATA,lr=5e-5,rank=8,
                   torch_version=str(torch.__version__))
    if resume:
        folder,pin=resume
        meta=verify(folder,pin)
        if meta['signature']!=signature or not 0<meta['step']<steps:
            raise ValueError('Incompatible run')
        saved=load_file(folder/'adapter_model.safetensors')
        if saved.keys()!=get_peft_model_state_dict(model).keys():
            raise ValueError('Incompatible adapter')
        set_peft_model_state_dict(model,saved)
        state=torch.load(folder/'state.pt',map_location='cpu',weights_only=True)
        opt.load_state_dict(state['optimizer'])
        torch.set_rng_state(state['cpu'])
        if state['cuda']:
            torch.cuda.set_rng_state_all(state['cuda'])
        start=meta['step']
    def loss(row):
        guard()
        x,y=(torch.tensor([seq],device=model.device) for seq in row)
        value=model(input_ids=x,labels=y,use_cache=False).loss
        if not torch.isfinite(value):
            raise FloatingPointError('Non-finite loss')
        return value
    @torch.no_grad()
    def assess():
        model.eval()
        return sum(loss(row).item() for row in valid)/len(valid)
    initial=meta['initial'] if resume else assess()
    model.train()
    last=None
    for i in range(start,steps):
        opt.zero_grad(set_to_none=True)
        value=loss(train[i])
        value.backward()
        torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
        opt.step()
        if i==0 or (i+1)%interval==0 or i+1==steps:
            last=checkpoint(root,model,opt,dict(step=i+1,signature=signature,
                                                initial=initial,loss=value.item()))
    final=assess()
    return last,dict(initial=initial,final=final,improved=final<initial,
                     validation_size=len(valid),mastery_certified=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus',type=Path,required=True)
    parser.add_argument('--revision',required=True)
    parser.add_argument('--storage',type=Path,required=True)
    parser.add_argument('--session',required=True)
    parser.add_argument('--stop-at',type=int,required=True,help='Provider stop time, Unix seconds')
    parser.add_argument('--steps',type=int,required=True)
    parser.add_argument('--resume',nargs=2,metavar=('DIRECTORY','PIN'))
    a=parser.parse_args()
    if not 1<=a.steps<=722 or not re.fullmatch('[0-9a-f]{40}',a.revision):
        parser.error('Exact base revision and bounded steps required')
    if not re.fullmatch('[A-Za-z0-9_-]{1,60}',a.session):
        parser.error('Invalid session name')
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        parser.error('BF16 GPU required')
    if not os.path.ismount(a.storage) or a.storage.resolve()==Path('/') or a.storage.stat().st_dev==Path('/').stat().st_dev:
        parser.error('Separate verified persistent mount required')
    if not 180<a.stop_at-time.time()<=2700:
        parser.error('Invalid stop window')
    deadline=a.stop_at-120
    training,validation=corpus(a.corpus)
    root=a.storage/a.session
    root.mkdir(mode=0o700,exist_ok=False)
    probe=root/'probe'
    nonce=os.urandom(32)
    probe.write_bytes(nonce)
    if probe.read_bytes()!=nonce:
        raise IOError('Storage failed')
    kwargs=dict(revision=a.revision,local_files_only=True,trust_remote_code=False)
    tok=AutoTokenizer.from_pretrained(BASE,**kwargs)
    train=[encode(tok,m) for m in training]
    valid=[encode(tok,m) for m in validation]
    if time.time()>=deadline:
        raise TimeoutError()
    base=AutoModelForCausalLM.from_pretrained(BASE,torch_dtype=torch.bfloat16,
                                              device_map={'':0},use_safetensors=True,**kwargs)
    base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
    identity=dict(base=BASE,revision=a.revision,
                  token_hash=sha256(json.dumps([train,valid]).encode()).hexdigest())
    resume=(Path(a.resume[0]),a.resume[1]) if a.resume else None
    _,report=tune(base,train,valid,root,identity,a.steps,5,deadline,resume)
    (root/'validation.json').write_text(json.dumps(report,allow_nan=False))
    print(json.dumps(report))


if __name__=='__main__':
    main()
