import pytest
from logos_resource_runtime import admission, probe, MIB


def plan(ram=32*1024*MIB, **kwargs):
    data = dict(weights_bytes=9*1024*MIB, kv_bytes_per_token=256*1024,
                prompt_tokens=3000, output_tokens=1000, available_ram_bytes=ram, cpu_threads=8)
    data.update(kwargs)
    return admission(**data)


def test_admitted():
    r=plan(); assert r['admitted_estimate'] and r['context_tokens']==4096
    assert r['options']==dict(num_ctx=4096,num_thread=8,num_gpu=0,num_predict=1000)
    assert not r['inference_authorized'] and not r['actual_memory_verified']


def test_insufficient():
    r=plan(4*1024*MIB); assert not r['admitted_estimate'] and r['options'] is None


def test_context_never_truncated():
    assert plan(prompt_tokens=4096)['context_tokens']==5120
    assert not plan(prompt_tokens=120000)['admitted_estimate']


@pytest.mark.parametrize('bad',[{'weights_bytes':True},{'kv_bytes_per_token':0},
    {'prompt_tokens':131072},{'cpu_threads':-1},{'output_tokens':1.5}])
def test_invalid(bad):
    with pytest.raises(ValueError): plan(**bad)


def test_measured_child():
    r=probe(); assert not r['sandbox_qualified'] and not r['candidate_executed']
    assert r['limits']==dict(address_space_denied=True,file_descriptors_denied=True,file_growth_denied=True)
