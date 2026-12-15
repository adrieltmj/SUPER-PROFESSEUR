# V3 method learning (stage 02)
V3 Foundation run 49596129501 succeeded. This optional objective ranks the
canonical correct grounded expression above a known wrong alternative for the
same prompt. It combines ordinary supervised token cross entropy with
weight * softplus(0.2 - (mean_logp_correct - mean_logp_wrong)).
Mean log probabilities cover only completion tokens and EOS, with padding
and prompt masked. Default experimental weight 0.25 is an uncalibrated
engineering choice. Only all 576 canonical training rows are allowed in the
new mode; validation/transfer rows are excluded. Existing train calls use
weight zero; no extra negative pass in that mode. Pairwise losses recorded.
This is not DPO (no reference policy) and does not prove semantic reasoning.
It requires more compute per optimizer step. Torch tests skip where torch
is absent; actual gradient and training runtime must be verified on a
suitable machine before interpreting results. No training or launch in
this commit. Next compare against ordinary SFT under a declared compute
budget; hold out new context groups and do not promote automatically.
