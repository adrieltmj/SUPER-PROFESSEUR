# LOGOS final integration audit — experimental pilot

Sources: LOGOS 6efa069ba3ac43c304cd0bd582a1b4ce16a5e6bd and CUDA c855104fff3dc678e2dad4ec97459cda0d37f062. Both Foundation workflows passed separately. This integration branch includes both source sets without merging either draft into main.

## Safety and cost gates
- Run integrated CI; verify exact commit, no skipped required neural smoke checks.
- Obtain the pinned 135M checkpoint and dependencies using authorized access. Private repository checkout requires separately configured credentials; never commit keys. The bootstrap uses bounded test and training inputs, but installation/download time is not covered by the process training timeout.
- Verify a real provider-side stopAt lease atomically with start, unlocked pod, allowed price, actual available balance and storage. The connected start tool does not accept stopAt; the operator REST controller requires a scoped key in a secure environment. Do not launch without this gate.
- Use a fresh /workspace output and verify stop after success, failure or timeout. A shell timeout alone never stops billing.
- Capture adapter, reports, exact token counts and actual billed runtime. First run adaptive only; uniform comparison is a separate authorized session. No automatic extension, promotion, or termination.
- Initial pilot: SmolLM2 135M, 32 examples, 16,384 input-token limit, one epoch, 10 minute process timeout. Proposed 15 minute provider lease includes startup; it may expire before the pilot finishes. No guarantee of duration or quality.
- The numeric verifier rejects huge exponent representations. Controller rejects an expired lease or wrong-project stop.

## Remaining validation
A successful Foundation workflow is not a live model test. Real tokenizer and forward/backward execution, CUDA, authenticated repository access, provider stop behavior, and independent evaluation remain unverified. No GPU session was started during this integration. No claim of learning gains or actual cost savings. Do not merge draft code into main or promote an adapter merely because unit tests pass.

## Local CPU smoke evidence
Foundation workflow 49128303042 succeeded for integrated commit 7f99f6a827c6811ff8374a6afa7603df57e42905. Its dependency setup does not explicitly install PyTorch. Audit found a top-level attention-module path bug in attach(); fixed with rpartition in 7dfe24d4cb71da34cd9c79d91946f3c2955936cf. A local CPU experiment using copied corrected encode/attach/tensor_digest/train functions, PyTorch 2.10.0+cpu, a tiny randomly initialized causal attention network and synthetic arithmetic examples completed 8 optimizer steps on 32 examples: 512 trainable adapter parameters changed, 4,768 frozen parameters retained identical SHA-256, safetensors reload matched adapter SHA-256. This is not a run of the full repository or the pretrained SmolLM2 checkpoint. The equivalent regression test is now in tests/test_logos_real_cpu.py (requires torch and safetensors; skips if missing). No Transformers installation or pretrained model cache was available in the local environment. Real checkpoint and actual CUDA/provider lease tests remain required.

## V3 trace verification
`python -m super_professeur.logos_reasoning_verifier path/to/report.json` audits the paired V3 report offline, checking case IDs, operands, subtraction, divisors, intermediate values and final answer using bounded exact rational arithmetic. It certifies only the documented two-line grammar, not arbitrary valid proofs. Unsupported alternatives remain uncertified. V3 uses only two arithmetic families and partitions by i modulo 8, which also separates some operand values (e.g. equation coefficients 3 and 7); its scores must not be interpreted as a broad reasoning benchmark. V3 training workflow is unchanged by these files and no new training is triggered by them. The verifier does not change model weights or auto-promote.

## LOGOS SELF-CORRECTION
The opt-in `logos_self_correction.correct(student,row)` loop checks exact trusted V3 curriculum rows and uses categorical verifier feedback, never the teacher's expected answer or untrusted generated text in retry instructions. Defaults: two attempts and 192 requested output tokens; absolute caps: three and 288. It abstains if no trace is certified, stops on provider error, and does not modify weights. Tests use fake students; real improvement, latency, input-token use and actual billing remain unmeasured. The caller must bound backend runtime and costs independently. Current support is restricted to two arithmetic families and the verifier's strict grammar. No new paid training is triggered.
