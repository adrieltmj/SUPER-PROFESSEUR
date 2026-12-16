# V6-R2: corrected execution revision (inactive)
The scientific plan remains V6-R1, including the exact diagnostic and corpus
hashes, two arms, 24 optimizer steps per arm and 30-minute total job timeout.
No new training or model download is authorized. The previous R1 run failed
before optimization; the historical audit fix was validated against all three
real archives in run 49753697167. R2 has its own closed activation flag,
confirmation, workflow and branch. R1's main-branch entry point is retired.
The R2 job requires a first-attempt branch creation event, exact commit message,
and failed previous run. The runner checks event identity independently.
Historical replay is repeated before dependency installation and again before
model loading. New evidence records execution identity and runtime mismatches.
Offline replay requires exact receipts in addition to original retention and
tensor checks. No automatic promotion. These checks are not a security boundary
against arbitrary repository editors or branch deletion/recreation.
A separate explicit authorization and activation commit will be required.
CI is software only. Environment compatibility, runtime and real gains remain
unverified for R2. No RunPod.
