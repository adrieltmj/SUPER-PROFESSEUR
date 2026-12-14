"""Independent paired evaluation: question-only GPU inference, offline grading.

No training, checkpoint selection, or automatic promotion. External examiner
must supply a committed question set and keep the key outside the GPU.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time
from .logos_omega_examiner import read_committed,validate_inference_questions
from .logos_omega_gpu_diagnostic import MODEL,REVISION
from .logos_omega_gpu_train import write_json
from .logos_omega_neural import parameter_digest
from .logos_omega_pretrained_pilot import append_record

MAX_OUTPUT=384
BASE_SHA="5198a3cba1a6b77f4bc25c1a8eb155ce20cf9c73323bfce5870ac4dce39ac06e"

def adapter_manifest(path,expected_sha):
    p=Path(path)
    if p.is_symlink() or not p.is_dir():raise ValueError("Invalid adapter directory")
    manifest=p/"manifest.json"
    if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size>65536:
        raise ValueError("Invalid adapter manifest")
    raw=manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:
        raise ValueError("Adapter manifest commitment mismatch")
    m=json.loads(raw)
    if type(m) is not dict or not {"adapter_config.json","adapter_model.safetensors"}<=set(m):
        raise ValueError("Incomplete adapter")
    if not set(m)<={"adapter_config.json","adapter_model.safetensors","README.md"}:
        raise ValueError("Unexpected adapter files")
    for n,h in m.items():
        f=p/n
        if f.is_symlink() or not f.is_file() or not 0<f.stat().st_size<=64*1024**2:
            raise ValueError("Invalid adapter file")
        if hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError("Adapter hash mismatch")
    config=json.loads((p/"adapter_config.json").read_text())
    if config.get("base_model_name_or_path")!=MODEL or config.get("peft_type")!="LORA" or config.get("r")!=8 or set(config.get("target_modules",[]))!={"q_proj","v_proj"}:
        raise ValueError("Unexpected adapter configuration")
    return m

def select_range(rows,offset=0,count=None):
    if type(offset) is not int or not 0<=offset<len(rows):
        raise ValueError("Invalid exam offset")
    if count is None:count=len(rows)-offset
    if type(count) is not int or not 1<=count<=len(rows)-offset:
        raise ValueError("Invalid exam count")
    return rows[offset:offset+count]

def evaluate(questions,question_sha,adapter,manifest_sha,adapter_sha,root,*,confirm=False,offset=0,count=None,internal_diagnostic=False):
    if confirm is not True:raise ValueError("Explicit evaluation authorization required")
    rows=read_committed(questions,question_sha)
    if internal_diagnostic is True:
        from .logos_omega_internal_diagnostic import validate_transport,MODE
        manifest=validate_transport(rows)
        mode=MODE
    else:
        manifest=validate_inference_questions(rows)
        mode="neural_only"
    total_cases=len(rows)
    rows=select_range(rows,offset,count)
    files=adapter_manifest(adapter,manifest_sha)
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    start=time.monotonic()
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    from peft.utils import get_peft_model_state_dict
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Dedicated BF16 GPU required")
    opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
    tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
    base=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,
         device_map={"":"cuda:0"},use_safetensors=True,**opts)
    model=PeftModel.from_pretrained(base,adapter,is_trainable=False,local_files_only=True).eval()
    if parameter_digest(get_peft_model_state_dict(model))!=adapter_sha:raise ValueError("Candidate identity mismatch")
    frozen={n:p for n,p in model.named_parameters() if "lora_" not in n}
    if parameter_digest(frozen)!=BASE_SHA:raise ValueError("Base identity mismatch")
    if any(p.requires_grad for p in model.parameters()):raise RuntimeError("Unexpected trainable parameters")
    model.config.use_cache=True
    def predict(row):
        text=tokenizer.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=False,add_generation_prompt=True)
        encoded=tokenizer(text,return_tensors="pt",add_special_tokens=False).to("cuda:0")
        n=encoded["input_ids"].shape[-1]
        if n>1024:raise ValueError("Exam prompt token limit")
        out=model.generate(**encoded,max_new_tokens=MAX_OUTPUT,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,n:]
        return tokenizer.decode(out,skip_special_tokens=True).strip(),int(out.numel())
    before={};after={}
    with torch.inference_mode():
        for i,row in enumerate(rows,1):
            with model.disable_adapter():b,bn=predict(row)
            a,an=predict(row)
            if max(len(a),len(b))>4096:raise ValueError("Output exceeds examiner limit")
            before[row["id"]]=b;after[row["id"]]=a
            append_record(root/"progress.jsonl",{"id":row["id"],"index":i,"total":len(rows),"base_tokens":bn,"candidate_tokens":an})
            append_record(root/"raw_pairs.jsonl",{"id":row["id"],"base":b,"candidate":a})
    if parameter_digest(frozen)!=BASE_SHA:raise RuntimeError("Base changed")
    if parameter_digest(get_peft_model_state_dict(model))!=adapter_sha:raise RuntimeError("Adapter changed")
    write_json(root/"base.json",before);write_json(root/"candidate.json",after)
    summary={"question_file_sha256":question_sha,"inference_questions_digest":manifest["question_sha256"],
             "adapter_manifest_sha256":manifest_sha,"adapter_parameter_sha256":adapter_sha,
             "adapter_files":files,"base_parameter_sha256":BASE_SHA,"cases":len(rows),
             "offset":offset,"end":offset+len(rows),"total_cases":total_cases,
             "base_predictions_sha256":hashlib.sha256((root/"base.json").read_bytes()).hexdigest(),
             "candidate_predictions_sha256":hashlib.sha256((root/"candidate.json").read_bytes()).hexdigest(),
             "seconds":time.monotonic()-start,"mode":mode,"training_performed":False,
             "answer_key_loaded":False,"external_validation":False,"automatic_promotion":False}
    write_json(root/"report.json",summary)
    return summary

def merge_shards(questions,question_sha,reports,root,*,internal_diagnostic=False):
    """CPU-only assembly of completed contiguous shards, never infer or grade."""
    from .logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA
    rows=read_committed(questions,question_sha)
    if internal_diagnostic is True:
        from .logos_omega_internal_diagnostic import validate_transport,MODE
        manifest=validate_transport(rows)
        mode=MODE
    else:
        manifest=validate_inference_questions(rows)
        mode="neural_only"
    expected={"question_file_sha256":question_sha,
              "inference_questions_digest":manifest["question_sha256"],
              "base_parameter_sha256":BASE_SHA,"adapter_manifest_sha256":MANIFEST_SHA,
              "adapter_parameter_sha256":ADAPTER_SHA,"mode":mode,"total_cases":len(rows)}
    if not 1<=len(reports)<=len(rows):raise ValueError("Invalid shard count")
    shards=[]
    for report_path,report_sha in reports:
        report_path=Path(report_path)
        report=read_committed(report_path,report_sha)
        if type(report) is not dict or any(report.get(k)!=v for k,v in expected.items()):
            raise ValueError("Shard identity mismatch")
        for field in ("training_performed","answer_key_loaded","external_validation","automatic_promotion"):
            if report.get(field) is not False:raise ValueError("Invalid shard execution declaration")
        offset=report.get("offset");count=report.get("cases")
        if type(count) is not int:raise ValueError("Missing shard count")
        subset=select_range(rows,offset,count)
        if report.get("end")!=offset+count:raise ValueError("Shard range mismatch")
        ids={r["id"] for r in subset}
        b=read_committed(report_path.parent/"base.json",report.get("base_predictions_sha256"))
        c=read_committed(report_path.parent/"candidate.json",report.get("candidate_predictions_sha256"))
        for m in (b,c):
            if type(m) is not dict or set(m)!=ids or any(type(v) is not str or len(v)>4096 for v in m.values()):
                raise ValueError("Shard prediction coverage mismatch")
        shards.append((offset,offset+count,b,c,report_sha))
    shards.sort(key=lambda x:x[0])
    cursor=0;before={};after={};commitments=[]
    for offset,end,b,c,sha in shards:
        if offset!=cursor:raise ValueError("Shard gap or overlap")
        before.update(b);after.update(c);cursor=end
        commitments.append({"offset":offset,"end":end,"report_sha256":sha})
    if cursor!=len(rows):raise ValueError("Incomplete shard coverage")
    root=Path(root);root.mkdir(mode=0o700,exist_ok=False)
    write_json(root/"base.json",before);write_json(root/"candidate.json",after)
    summary={**expected,"cases":len(rows),"offset":0,"end":len(rows),
             "base_predictions_sha256":hashlib.sha256((root/"base.json").read_bytes()).hexdigest(),
             "candidate_predictions_sha256":hashlib.sha256((root/"candidate.json").read_bytes()).hexdigest(),
             "training_performed":False,"answer_key_loaded":False,"external_validation":False,
             "automatic_promotion":False,"shards":commitments,"operator_authenticity_verified":False}
    write_json(root/"report.json",summary)
    return summary

def main():
    import sys
    if len(sys.argv)>1 and sys.argv[1]=="merge":
        m=argparse.ArgumentParser(description="Assemble completed G7 shards offline.")
        m.add_argument("--questions",required=True,type=Path)
        m.add_argument("--questions-sha256",required=True)
        m.add_argument("--shard-report",action="append",nargs=2,required=True,metavar=("PATH","SHA256"))
        m.add_argument("--output",required=True,type=Path)
        m.add_argument("--internal-diagnostic",action="store_true")
        a=m.parse_args(sys.argv[2:])
        print(json.dumps(merge_shards(a.questions,a.questions_sha256,a.shard_report,a.output,internal_diagnostic=a.internal_diagnostic),indent=2))
        return
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--questions",required=True,type=Path)
    p.add_argument("--questions-sha256",required=True)
    p.add_argument("--adapter",required=True,type=Path)
    p.add_argument("--adapter-manifest-sha256",required=True)
    p.add_argument("--adapter-parameter-sha256",required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--offset",type=int,default=0)
    p.add_argument("--count",type=int)
    p.add_argument("--internal-diagnostic",action="store_true")
    p.add_argument("--confirm-evaluation",action="store_true")
    a=p.parse_args()
    print(json.dumps(evaluate(a.questions,a.questions_sha256,a.adapter,a.adapter_manifest_sha256,a.adapter_parameter_sha256,a.output,confirm=a.confirm_evaluation,offset=a.offset,count=a.count,internal_diagnostic=a.internal_diagnostic),indent=2))

if __name__=="__main__":main()
