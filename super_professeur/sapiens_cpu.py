"""Optional CPU inference against allowlisted pretrained checkpoints. Never imported by default API."""
import asyncio
import threading
from .contracts import ModelRequest,ModelResponse
from .providers import ProviderError

MODELS=("HuggingFaceTB/SmolLM2-135M-Instruct","HuggingFaceTB/SmolLM2-360M-Instruct","Qwen/Qwen2.5-1.5B-Instruct","Qwen/Qwen2.5-Math-1.5B-Instruct")

class CPUModel:
    def __init__(self,name,revision=None,allow_download=False):
        if name not in MODELS:
            raise ValueError("Model not allowlisted")
        if not revision:
            raise ValueError("Resolved checkpoint revision required")
        import re
        if not re.fullmatch(r"[0-9a-f]{40}",revision):
            raise ValueError("Expected immutable checkpoint SHA")
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
        torch.set_num_threads(2)
        options=dict(revision=revision,trust_remote_code=False,local_files_only=not allow_download)
        self.tokenizer=AutoTokenizer.from_pretrained(name,**options)
        self.model=AutoModelForCausalLM.from_pretrained(name,use_safetensors=True,**options).to("cpu").eval()
        self.name,self.revision,self.torch=name,revision,torch
        self._lock=threading.Lock()

    def _generate(self,request):
        if len(request.instruction)>12000:
            raise ProviderError("Prompt too large")
        with self._lock,self.torch.inference_mode():
            prompt=self.tokenizer.apply_chat_template([{"role":"user","content":request.instruction}],tokenize=False,add_generation_prompt=True)
            inputs=self.tokenizer(prompt,return_tensors="pt",add_special_tokens=False)
            if inputs["input_ids"].shape[-1]>3072:
                raise ProviderError("Context exceeds diagnostic bound")
            # Keep expensive CPU generation bounded.
            output=self.model.generate(**inputs,max_new_tokens=min(request.max_output_tokens,384),do_sample=False,pad_token_id=self.tokenizer.eos_token_id)
            text=self.tokenizer.decode(output[0,inputs["input_ids"].shape[-1]:],skip_special_tokens=True).strip()
            if not text:
                raise ProviderError("Empty model output")
            return ModelResponse(text,self.name+"@"+self.revision)

    async def generate(self,request: ModelRequest):
        return await asyncio.to_thread(self._generate,request)
