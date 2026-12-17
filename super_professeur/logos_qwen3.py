"""Proposed reference, never an automatic model selection or a download."""
from .logos_candidate import digest, resources

ORIGIN = "https://huggingface.co/Qwen/Qwen3-14B"
# Upload commit of the weights. Metadata/tokenizer versions must be pinned separately.
WEIGHT_REVISION = "f8c293defed9c6a8026291e8e7d780697e88d7af"
SHA256 = {
    "model-00001-of-00008.safetensors": "e942bdbdf08857d16a8fef7d1dae9fceabeb4e84def6043485fe2f6f085dab0e",
    "model-00002-of-00008.safetensors": "f7c9c6eee628f5ad831d2d1d292e120505e5fcadeb38f88b4d3c4cb86306ccf9",
    "model-00003-of-00008.safetensors": "dfb8c5df9404b41ad6ae74e8b6b367135f017b4467b884cf71b17c71954f18a9",
    "model-00004-of-00008.safetensors": "eab286fec759e3e59ab228621aefa0fef14ed56039e06f959e67257d5af7604d",
    "model-00005-of-00008.safetensors": "97f0dc2992e59da95c466eff6f4fd0c8335843bbc36ed5c913a6f5150748c0e6",
    "model-00006-of-00008.safetensors": "9e8e76a013cd5e253865b792991e0b410f869b136b3c500079b531b09198e99e",
    "model-00007-of-00008.safetensors": "0aee70ee6e91dc00d818804fb47f124d13ee4ad5b4a64553e09dbf9391cd5750",
    "model-00008-of-00008.safetensors": "0d6b92296e326d39bbbaeb32c3ec454ac606da843d4c8ffa8edf010b62b8c9e0"
}
DIMENSIONS = dict(hidden_size=5120, intermediate_size=17408, num_attention_heads=40,
                  num_hidden_layers=40, num_key_value_heads=8, head_dim=128,
                  vocab_size=151936, tie_word_embeddings=False,
                  max_position_embeddings=40960, attention_bias=False)
SHAPES = "dcc722d9b249f548f7393e63ec4e830701b0de3a864e9471bc1f35b2cf519105"
PARAMETERS = 14_768_307_200


def architecture_report():
    """Instantiate only meta tensors. Does not allocate or load model weights."""
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM
    with torch.device("meta"):
        model = Qwen3ForCausalLM(Qwen3Config(**DIMENSIONS))
    shapes = {k: list(v.shape) for k, v in model.named_parameters()}
    params = sum(v.numel() for v in model.parameters())
    if params != PARAMETERS or digest(shapes) != SHAPES:
        raise ValueError("unrecognized reference architecture")
    return dict(resources(params), weights_loaded=False, architecture="Qwen3ForCausalLM",
                shape_sha256=SHAPES, tensors=len(shapes), dimensions=DIMENSIONS,
                weight_revision=WEIGHT_REVISION, origin=ORIGIN, candidate_only=True)


def check_reference(scan):
    weights = {k: v for k, v in scan["files"].items() if k.endswith(".safetensors")}
    if (weights != SHA256 or scan["shape_sha256"] != SHAPES or
            scan["architecture"] != "qwen3" or scan["stored_elements"] != PARAMETERS):
        raise ValueError("not the published Qwen3-14B weight set")
    return {"weight_revision": WEIGHT_REVISION, "published_weight_hashes_match": True,
            "tokenizer_verified": False, "qualification_pass": False}
