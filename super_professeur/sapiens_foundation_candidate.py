"""Preparation IV: immutable candidate model and provisional pilot specification.

No model loading, downloads, training or allocation. Publisher metadata is not
an independently measured scientific capability or a license audit of our data.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from .genesis_certificates import checksum

VERSION="sapiens-foundation-candidate-v1"
MODEL_ID="Qwen/Qwen3-4B-Instruct-2507"
REVISION="cdbee75f17c01a7cc42f958dc650907174af0554"
MODEL_CARD="https://huggingface.co/"+MODEL_ID
MODEL_TREE=MODEL_CARD+"/tree/"+REVISION
PARAMETERS=4_000_000_000 # Rounded publisher count, not actual loaded tensors.
ARTIFACTS=("LICENSE","README.md","config.json","generation_config.json","merges.txt",
           "model-00001-of-00003.safetensors","model-00002-of-00003.safetensors",
           "model-00003-of-00003.safetensors","model.safetensors.index.json",
           "tokenizer.json","tokenizer_config.json","vocab.json")
MAX_SEQUENCE=2048
MAX_GENERATION=768

def candidate():
    return {"protocol":VERSION,
            "model":{"id":MODEL_ID,"revision":REVISION,"tokenizer_revision":REVISION,
                     "model_card":MODEL_CARD,"pinned_tree":MODEL_TREE,"publisher_license":"Apache-2.0",
                     "license_source":MODEL_CARD+"/blob/"+REVISION+"/LICENSE",
                     "reported_parameters_rounded":PARAMETERS,"reported_layers":36,
                     "reported_query_heads":32,"reported_kv_heads":8,
                     "reported_native_context":262144,"training_stage":"pretrained_and_instruction_posttrained",
                     "thinking_mode":"non_thinking","architecture":"causal_language_model"},
            "loading":{"trust_remote_code":False,"use_safetensors":True,
                       "allow_patterns":list(ARTIFACTS),"local_files_only_at_execution":True,
                       "revision_required":True,"artifact_sha256_verified":False},
            "pilot":{"objective":"supervised_structured_scientific_tool_selection_and_arguments",
                     "target_format":"canonical_json_tool_arguments_result",
                     "training_scope":"completion_tokens_only","adapter":"LoRA",
                     "rank":8,"alpha":16,"target_modules":["q_proj","v_proj"],
                     "base_weights_frozen":True,"dtype":"bfloat16",
                     "max_sequence_tokens":MAX_SEQUENCE,"max_new_tokens":MAX_GENERATION,
                     "batch_size":1,"gradient_accumulation":8,"epochs":1,"seed":20261213,
                     "learning_rate":"0.0001","generation":"greedy",
                     "automatic_truncation":False,"objective_predeclared_candidate_only":True},
            "resource_estimate":{"bf16_weight_bytes_approx":PARAMETERS*2,
                                 "fp32_weight_bytes_approx":PARAMETERS*4,
                                 "four_bit_raw_weight_bytes_approx":PARAMETERS//2,
                                 "bf16_weight_gib_approx":round(PARAMETERS*2/2**30,2),
                                 "preferred_gpu_vram_gib_for_trial":24,
                                 "preferred_host_ram_gib":32,"preferred_free_disk_gib":30,
                                 "actual_peak_vram_measured":False,
                                 "note":"Weight-only estimates exclude activations, gradients, adapters, optimizer, runtime and allocator overhead. 24 GiB is a provisional test target, not a guarantee."},
            "readiness":{"model_metadata_reviewed":True,"weights_downloaded":False,
                         "model_and_tokenizer_artifact_hashes_verified":False,
                         "license_file_reviewed_locally":False,
                         "full_environment_locked":False,"tokenizer_preflight_passed":False,
                         "baseline_inference_measured":False,"gradient_and_restart_dry_run_passed":False,
                         "training_data_rights_approved":False,"independent_suite_available":False,
                         "paid_compute_authorized":False},
            "candidate_selected":True,"technical_pilot_ready":False,"neural_quality_qualified":False,
            "automatic_promotion":False,
            "limitations":["Not a fresh pretraining run; this is a proposed adaptation of an existing instruction model.",
                           "Publisher model specifications do not establish superiority on our tasks.",
                           "Small synthetic corpus supports a narrow pilot, not broad scientific knowledge acquisition.",
                           "No artifact or tokenizer actually loaded. No new model rights inferred for project data."]}

def validate(spec):
    if spec!=candidate():raise ValueError("Candidate configuration differs from pinned specification")
    return {"configuration_sha256":checksum(spec),"candidate":spec,
            "ready_to_train":False,"execution_authorized":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    result=validate(candidate())
    with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
