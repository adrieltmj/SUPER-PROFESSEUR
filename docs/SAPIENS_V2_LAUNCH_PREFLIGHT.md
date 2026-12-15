# Corrective V2 launch preflight
The software gate is exercised with a complete synthetic report, including
negative tests for nonfinite losses, mismatched starting snapshots, failed
transfer and incorrect adapter identity. Fixtures are not training evidence.
A manual workflow checks runner CPU affinity, current memory headroom and
disk space before installing heavy dependencies. Minimum 2 logical CPUs,
4 GiB available RAM and 4 GiB free disk are conservative pilot admission
choices, not guarantees of completion or measured peaks. The shared
adapter and initial training metadata are saved before further diagnostics;
artifact upload on timeout/cancellation is not guaranteed.
No dispatch is performed by this commit. A manual RUN-V2 authorization
is still required; GitHub hosted minutes may be charged. The 30-minute job
limit includes setup. No RunPod launch, LOGOS training or release.
