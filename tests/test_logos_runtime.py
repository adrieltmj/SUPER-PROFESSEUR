"""Optional integration test with tiny random weights. No downloads, no training."""
import pytest
from super_professeur.logos_candidate import inventory
from super_professeur.logos_paired import run_verified


def test_tiny_dense_model(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from tokenizers import Tokenizer, models, pre_tokenizers
    from transformers import Qwen2Config, Qwen2ForCausalLM, PreTrainedTokenizerFast
    torch.manual_seed(7)
    vocab = {"[UNK]": 0, "[EOS]": 1, "YES": 2, "NO": 3, "answer": 4}
    backend = Tokenizer(models.WordLevel(vocab=vocab, unk_token="[UNK]"))
    backend.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer = PreTrainedTokenizerFast(tokenizer_object=backend, unk_token="[UNK]",
        eos_token="[EOS]", chat_template="{{ messages[0]['content'] }} answer")
    tokenizer.save_pretrained(tmp_path)
    model = Qwen2ForCausalLM(Qwen2Config(vocab_size=5, hidden_size=16,
        intermediate_size=32, num_hidden_layers=1, num_attention_heads=2,
        num_key_value_heads=2, max_position_embeddings=1024, eos_token_id=1))
    model.save_pretrained(tmp_path, safe_serialization=True, max_shard_size="4KB")
    scan = inventory(tmp_path)
    assert scan["shards"] > 1
    reference = dict(origin="random fixture", rights_reference="test only", revision="seed7",
                     parameters=sum(p.numel() for p in model.parameters()), files=scan["files"])
    with pytest.raises(ValueError, match="14B"):
        run_verified(tmp_path, reference, seed=4, count=1, allow_inference=True)
    result = run_verified(tmp_path, reference, seed=4, count=1, seconds=120,
                          allow_inference=True, target_14b=False)
    assert result["paired_complete"] and result["alone"]["completed"] == 5
    assert result["assisted"]["completed"] == 5
    assert result["parameters_loaded"] == reference["parameters"]
    assert result["identity"]["checkpoint_integrity_verified"]
    assert not result["qualification_pass"] and not result["training_authorized"]


def test_qwen3_dimensions_without_weights():
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from super_professeur.logos_qwen3 import architecture_report
    report = architecture_report()
    assert report["tensors"] == 443 and report["parameters"] == 14_768_307_200
    assert not report["weights_loaded"]
