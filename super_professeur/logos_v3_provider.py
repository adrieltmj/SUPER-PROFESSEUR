"""Explicitly loaded, immutable LOGOS V3 experimental inference provider.

Never downloads, trains, provisions compute or automatically promotes a model.
One request at a time, including when the client cancels an awaiting request.
"""
import asyncio
import threading
from pathlib import Path
from .contracts import ModelRequest,ModelResponse
from .providers import ProviderError
from .logos_omega_gpu_exam import adapter_manifest,BASE_SHA
from .logos_omega_gpu_diagnostic import MODEL,REVISION,MAX_OUTPUT
from .logos_omega_neural import parameter_digest

ADAPTER_SHA="55244418a8a5141679151d0c6785d7dae38ab476b769157976a7a5e6cfe6b7e8"
MANIFEST_SHA="81b1b1bc3cedf9b34f20429a2b2b76e24132a963586d41786b1a8193780f97c5"
PROVIDER="logos-v3-experimental"

class VerifiedV3:
    def __init__(self,*,model,tokenizer,torch):
        self._model=model
        self._tokenizer=tokenizer
        self._torch=torch
        self._lock=threading.Lock()

    @classmethod
    def load(cls,adapter,*,confirm=False):
        if confirm is not True:raise ValueError("Explicit experimental inference authorization required")
        adapter=Path(adapter)
        adapter_manifest(adapter,MANIFEST_SHA)
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
        from peft import PeftModel
        from peft.utils import get_peft_model_state_dict
        if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():
            raise RuntimeError("Dedicated BF16 GPU required")
        free,total=torch.cuda.mem_get_info()
        if free<20*1024**3:raise RuntimeError("Insufficient free VRAM")
        opts={"revision":REVISION,"local_files_only":True,"trust_remote_code":False,"token":False}
        tokenizer=AutoTokenizer.from_pretrained(MODEL,**opts)
        base=AutoModelForCausalLM.from_pretrained(MODEL,torch_dtype=torch.bfloat16,device_map={"":"cuda:0"},use_safetensors=True,**opts)
        model=PeftModel.from_pretrained(base,adapter,is_trainable=False,local_files_only=True).eval()
        frozen={n:p for n,p in model.named_parameters() if "lora_" not in n}
        if parameter_digest(frozen)!=BASE_SHA or parameter_digest(get_peft_model_state_dict(model))!=ADAPTER_SHA:
            raise ValueError("Pinned V3 identity mismatch")
        if any(p.requires_grad for p in model.parameters()):raise RuntimeError("Unexpected trainable parameters")
        model.config.use_cache=True
        return cls(model=model,tokenizer=tokenizer,torch=torch)

    def _generate(self,request):
        if not self._lock.acquire(blocking=False):raise ProviderError("Experimental model busy")
        try:
            tokenizer=self._tokenizer
            message=tokenizer.apply_chat_template([{"role":"user","content":request.instruction}],tokenize=False,add_generation_prompt=True)
            encoded=tokenizer(message,return_tensors="pt",add_special_tokens=False).to("cuda:0")
            n=encoded["input_ids"].shape[-1]
            if n>1024:raise ProviderError("Input token limit")
            with self._torch.inference_mode():
                out=self._model.generate(**encoded,max_new_tokens=request.max_output_tokens,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,n:]
            if int(out.numel())>=request.max_output_tokens:raise ProviderError("Incomplete generation")
            text=tokenizer.decode(out,skip_special_tokens=True).strip()
            if not text or len(text)>4096:raise ProviderError("Invalid generation")
            return ModelResponse(text=text,provider=PROVIDER)
        except (RuntimeError,ValueError,TypeError) as exc:
            raise ProviderError("Experimental inference failed") from exc
        finally:
            self._lock.release()

    async def generate(self,request:ModelRequest):
        if not isinstance(request,ModelRequest) or len(request.instruction)>1024 or not 1<=request.max_output_tokens<=MAX_OUTPUT:
            raise ProviderError("Request outside experimental limits")
        return await asyncio.to_thread(self._generate,request)
