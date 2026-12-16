# SAPIENS V5 stage 02 — protected rehearsal
The verified V4 archive recorded 104 optimization steps and 416 examples,
then restored step zero because both candidate checkpoints lost baseline
correct cases. Increase the planned rehearsal share from 184/832 (22.1%)
to 368/736 (50%) in a future experiment. The new anchor bank draws only
from historical training: 96 original V1, 96 additional V2, 96 V3
contrastive rows (complete contexts), and all 80 V3 direct rows. Preserve
balanced YES/NO coverage in each conceptual family/language. Every pair
contains distinct source families; the first two pairs cover all four
sources. Exact historical and V4 reserved prompts are excluded.
Stage 02 supplies only canonical anchors and paired ordering. The
future adaptive curriculum must integrate two anchors and two new rows
per batch. More rehearsal may reduce new learning; only a paired model
experiment can establish the tradeoff. No optimizer, model download,
training, or promotion. No claim of preventing catastrophic forgetting.
