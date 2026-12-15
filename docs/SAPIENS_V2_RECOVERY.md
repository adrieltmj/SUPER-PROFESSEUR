# V2 recovery
Run 49588827768 completed initial training, saved shared.safetensors and initial.json
in artifact 16903087567, then stopped on "No observed errors to target".
This recovery loads the same pinned base and checks frozen and adapter tensor
digests before evaluating. No optimizer steps. Training diagnostic is repeated
because the first run did not persist raw observations. 300 held-out synthetic
cases plus 384 training cases. No comparative gain or independent qualification
can be inferred. A lack of eligible errors is not a failure of initial training.
The recovery branch is separate from main. No RunPod or LOGOS weights used.

Main now persists training observations and uses a separate shared-diagnostic.json
when fewer than four errors exist. No fake comparative report is emitted.
