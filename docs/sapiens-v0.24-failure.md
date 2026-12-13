# V0.24 diagnostic — 2026-12-13

Run 49082565018, commit 0882aea6996e02ecdebb06e245603adb0b401dc3.
Artifact 16663485995, ZIP SHA256 aa9e604e6ed9cf0d06ede0be0c321569291dba5db15ac729e61d7c46943a4f6e (verified against downloaded bytes).
Contains report.json and rejected_adapter.safetensors. No promotion.

| Split | Before | After |
| --- | ---: | ---: |
| validation | 29/48 | 28/48 |
| transfer | 12/48 | 24/48 |
| fresh_transfer | 0/48 | 0/48 |

128 optimization steps, 512 examples, frozen base digest unchanged.
Eight previously correct validation cases became incorrect; seven previously wrong cases improved.
After training: product 0/8 (all predicted N1+N2), discount 0/8, difference 4/8.
All 24 subtract-then-multiply fresh cases incorrectly predicted N1*N2-N3.
All 24 add-then-divide fresh cases also failed.

V0.24 replay selected the first 160 of 192 ordered foundation rows, omitting discount from replay (not from original training). This is a concrete imbalance, not proof of causality.
V0.25 proposes balanced replay across all 12 family/language strata and supervised contrastive preference using existing training-only rejected expressions. Keep held-out rows unchanged; fresh_transfer is now a repeatedly observed development diagnostic, not independent evidence. No evaluation rows enter training. No promotion until all gates pass; independent external evaluation still required.
