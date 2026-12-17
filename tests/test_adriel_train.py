import importlib.util
from pathlib import Path
import tempfile
import time
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(n) for n in ('peft','torch','transformers')), 'LoRA dependencies')
class Recovery(unittest.TestCase):
    def test_resume(self):
        import torch
        from transformers import Qwen3Config,Qwen3ForCausalLM
        from safetensors.torch import load_file
        from tools.adriel_train import tune, verify, encode
        torch.set_num_threads(1)
        def tiny():
            torch.manual_seed(42)
            return Qwen3ForCausalLM(Qwen3Config(vocab_size=64,hidden_size=32,intermediate_size=64,
                        num_hidden_layers=2,num_attention_heads=4,num_key_value_heads=2,head_dim=8))
        class Tokenizer:
            eos_token_id=2
            def apply_chat_template(self,*a,**kw):
                return [1,3,4]
            def encode(self,text,**kw):
                return [int(text),9]
        data=[encode(Tokenizer(),[{'content':str(i)}]) for i in range(10,15)]
        self.assertEqual(data[0][1],[-100,-100,-100,10,9,2])
        with tempfile.TemporaryDirectory() as tmp:
            def run(name,n,previous=None,identity='tiny',deadline=None):
                path=Path(tmp)/name
                path.mkdir()
                return tune(tiny(),data[:4],data[4:],path,identity,n,2,
                            deadline or time.time()+60,previous)
            full,_=run('full',4)
            part,_=run('part',2)
            resumed,report=run('restart',4,part)
            self.assertFalse(report['mastery_certified'])
            left,right=[load_file(p/'adapter_model.safetensors') for p,_ in (full,resumed)]
            self.assertTrue(left and left.keys()==right.keys())
            self.assertTrue(all(torch.equal(left[k],right[k]) for k in left))
            with self.assertRaises(ValueError):
                run('wrong',4,part,'different')
            with self.assertRaises(TimeoutError):
                run('expired',4,deadline=time.time()-1)
            with (part[0]/'state.pt').open('ab') as f:
                f.write(b'!')
            with self.assertRaises(ValueError):
                verify(*part)
