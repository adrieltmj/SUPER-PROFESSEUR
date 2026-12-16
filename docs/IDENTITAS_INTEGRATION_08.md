# IDENTITAS INTEGRATION 08 — TITAN ADAPTIVE INTELLIGENCE
Offline resource policy and in-process session accounting for the three
SAPIENS scientific tools. Unknown or <256 MiB available RAM blocks work;
<1024 MiB or single logical CPU limits work to 20000 units and 3 calls;
otherwise 250000 units and 10 calls. These initial heuristic thresholds
are not measured RAM or time bounds. The local_policy adapter calls the
existing sapiens_resources detector; this adapter was not exercised in the
isolated test suite. Validated proposals are charged before execution,
including failed executions. A lock serializes charging and prevents
duplicate proposal digests within the same session. No persistent quota,
global concurrency cap, authentication, process isolation, hard time limit,
GPU scheduling, thermal profiling or measured device qualification.
The underlying bridge can still be called directly; API integration must
enforce this wrapper. No automatic remote compute or training.
Local pytest: 17 new tests passed in 0.06s, 284 combined tests in 0.43s.
Not full repository CI. No inference, compilation, RunPod or Actions.
