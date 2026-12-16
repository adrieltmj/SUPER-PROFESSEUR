# V5 full-model preflight (prepared, not authorized)
The draft workflow is inert on draft branches. A separate explicit
authorization is needed to activate a single CPU job on the exact
diagnostic branch with the exact commit message and changed workflow.
Maximum job time 15 minutes; model diagnostic step 8 minutes.
No optimizer, training, final evaluation, GPU or RunPod action.
Download the original V3 mixed archive via GitHub Actions API and
verify SHA-256 before extraction. Revalidate lineage, corpus,
tokenization, finite forward loss, actual perturbation and restore.
Publish only the JSON diagnostic report; omit adapter copies.
CPU minutes may count against the account allowance. If any step
fails, do not retry automatically or proceed to training.
