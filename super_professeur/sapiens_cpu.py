"""Optional CPU inference against allowlisted pretrained checkpoints. Never imported by default API."""
import asyncio
import threading
from .contracts import ModelRequest,ModelResponse
from .providers import ProviderError
from .sapiens_v7_compute_gate import LOCAL_COMPUTE, ComputeBusy
from .sapiens_v7_titan_host import host_profile
from .sapiens_v7_shared_thermal import cpu_thread_budget
from .sapiens_v7_mobile import policy, read_state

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
        torch.set_num_threads(cpu_thread_budget(host_profile().cpus, policy(read_state())))
        options=dict(revision=revision,trust_remote_code=False,local_files_only=not allow_download)
        self.tokenizer=AutoTokenizer.from_pretrained(name,**options)
        self.model=AutoModelForCausalLM.from_pretrained(name,use_safetensors=True,**options).to("cpu").eval()
        self.name,self.revision,self.torch=name,revision,torch
        self._lock=threading.Lock()

    def _generate(self,request):
        if len(request.instruction)>12000:
            raise ProviderError("Prompt too large")
        with self._lock,self.torch.inference_mode():
            self.torch.set_num_threads(cpu_thread_budget(host_profile().cpus, policy(read_state())))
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
        try:
            return await LOCAL_COMPUTE.run(self._generate,request,timeout=120,exclusive=True)
        except ComputeBusy as exc:
            raise ProviderError("Local compute capacity unavailable") from exc
        except TimeoutError as exc:
            raise ProviderError("CPU generation timed out") from exc

    def _generate_profile(self,question,system_prompt,max_new_tokens):
        """Operator-only experiment. Separate from the normal API's 384-token cap."""
        if not isinstance(question,str) or not question.strip() or len(question)>2000:
            raise ProviderError("Invalid diagnostic question")
        if not isinstance(system_prompt,str) or not system_prompt.strip() or len(system_prompt)>1000:
            raise ProviderError("Invalid diagnostic system prompt")
        if type(max_new_tokens) is not int or not 1<=max_new_tokens<=1024:
            raise ProviderError("Diagnostic token budget exceeded")
        import time
        with self._lock,self.torch.inference_mode():
            prompt=self.tokenizer.apply_chat_template(
                [{"role":"system","content":system_prompt},{"role":"user","content":question}],
                tokenize=False,add_generation_prompt=True)
            inputs=self.tokenizer(prompt,return_tensors="pt",add_special_tokens=False)
            n=inputs["input_ids"].shape[-1]
            if n>3072:raise ProviderError("Context exceeds diagnostic bound")
            start=time.monotonic()
            output=self.model.generate(**inputs,max_new_tokens=max_new_tokens,do_sample=False,
                                       pad_token_id=self.tokenizer.eos_token_id)
            generated=output[0,n:]
            count=int(generated.shape[-1])
            eos=self.model.generation_config.eos_token_id
            stops=set(eos if isinstance(eos,list) else [eos])
            if self.tokenizer.eos_token_id is not None:stops.add(self.tokenizer.eos_token_id)
            ended=bool(count and int(generated[-1].item()) in stops)
            text=self.tokenizer.decode(generated,skip_special_tokens=True).strip()
            return {"text":text,"provider":self.name+"@"+self.revision,"prompt_tokens":int(n),
                    "generated_tokens":count,"budget":max_new_tokens,
                    "stop_reason":"eos" if ended else "token_limit" if count>=max_new_tokens else "other",
                    "seconds":round(time.monotonic()-start,3)}

    async def generate_profile(self,question,system_prompt,max_new_tokens=1024):
        return await asyncio.to_thread(self._generate_profile,question,system_prompt,max_new_tokens)
