"""Paired local evaluation. Run from the repository root with python -m tools.adriel_comparison."""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
from .athena_adriel import reserved

REV = '40c069824f4251a91eefaf281ebe4c544efd3e18'
PIN = 'bd495929171650541145f5930f34ae44f865c600b316b9bd2d06a98c52674b5b'


def prompt(p):
    return [dict(role='system',content='Donne uniquement le résultat numérique exact sans unité ni commentaire. Utilise une fraction pour un résultat non entier.'),
            dict(role='user',content=p['question']+(' Unité demandée : '+p['unit'] if p['unit'] else ''))]


def verify(folder):
    raw=(folder/'checks.json').read_bytes()
    if sha256(raw).hexdigest()!=PIN:
        raise ValueError('Unexpected checkpoint')
    for file in ['adapter_model.safetensors','adapter_config.json','progress.json']:
        if sha256((folder/file).read_bytes()).hexdigest()!=json.loads(raw)[file]:
            raise ValueError(file)
    return json.loads((folder/'progress.json').read_text())['step']==100


def evaluate(folder, out):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel
    if not verify(folder):
        raise ValueError('Invalid step')
    cases=reserved()
    if len(cases)!=72 or len({p['id'] for p in cases})!=72:
        raise ValueError('Unexpected exam')
    out.mkdir(exist_ok=False)
    kwargs=dict(revision=REV,local_files_only=True,trust_remote_code=False)
    tok=AutoTokenizer.from_pretrained('Qwen/Qwen3-14B',padding_side='left',**kwargs)
    base=AutoModelForCausalLM.from_pretrained('Qwen/Qwen3-14B',torch_dtype=torch.bfloat16,
                                             device_map={'':0},use_safetensors=True,**kwargs)
    model=PeftModel.from_pretrained(base,folder,local_files_only=True,is_trainable=False).eval()
    with torch.inference_mode():
        for name in ('adriel','base'):
            answers={}
            with (model.disable_adapter() if name=='base' else nullcontext()):
                for start in range(0,len(cases),12):
                    batch=cases[start:start+12]
                    inputs=tok.apply_chat_template([prompt(p) for p in batch],tokenize=True,
                        add_generation_prompt=True,enable_thinking=False,padding=True,
                        return_dict=True,return_tensors='pt').to(model.device)
                    result=model.generate(**inputs,max_new_tokens=32,do_sample=False,
                                          pad_token_id=tok.pad_token_id)
                    texts=tok.batch_decode(result[:,inputs.input_ids.shape[1]:],skip_special_tokens=True)
                    answers.update({p['id']:v.strip() for p,v in zip(batch,texts,strict=True)})
                    print(name,len(answers),flush=True)
            (out/(name+'.json')).write_text(json.dumps(answers,ensure_ascii=False))
            print(json.dumps(reserved(answers)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    evaluate(args.folder,args.out)
