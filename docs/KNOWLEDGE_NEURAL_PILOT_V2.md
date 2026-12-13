# Knowledge V1 results and paired-order V2 experiment

V1 run 49101375300, commit ddd6bf702a04a3e0c2a3cc0ae443add93f8daadc. Artifact 16671705552 downloaded and verified: ZIP SHA256 7b4b54d27eb98c987bf45b0e2ad95b50720dcd0007de1291deb2a2d49f7ecdbd. Report SHA256 2ac30767e3b9e811aa41da6cdd0e43eb26ad9db0ff8c2e96a815dcbe7dde1c18.

98 steps, 392 examples, 460800 changed trainable parameters, frozen base unchanged. The workflow exited 1 because the quality gate rejected the trained adapter, not because the optimizer crashed.

Validation: exact 0/54 -> 25/54, both orders 0/27 -> 4/27. Test: exact 0/54 -> 26/54, both orders 0/27 -> 5/27. On test 16 of 27 pairs produced the same letter twice and six produced the wrong reversed pair. Baseline outputs never matched the required answer-only format, so gains in exact format compliance are not proof of semantic learning. Lexical recall F1 learned 0.14624 -> 0.16556, unseen 0.10754 -> 0.13509; not factual accuracy. No promotion.

V2 tests one substantially changed hypothesis: 196 recall examples plus both orders for 158 training concepts (316 selections), 512 total, 128 steps, same pinned base, LR 0.0003, rank 8. Training negatives are selected from the same discipline by lexical overlap, not from held-out documents. The previous evaluation is reused strictly as a development diagnostic and is no longer a fresh test. V1 report hash and evaluation identity checked; original threshold 21/27 in both orders and all existing V1 quality checks retained, plus V1 comparison and preservation of previously correct pairs. External independent scientific evaluation and SAPIENS release gates remain open. No paid API or GPU. No automatic promotion or change to main.
