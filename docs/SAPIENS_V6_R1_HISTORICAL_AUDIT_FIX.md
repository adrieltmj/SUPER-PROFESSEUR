# V6-R1 historical audit false rejection
Run 49752356708 failed before either optimizer was created. In the historical
V5 report, tier() produces int keys, while JSON deserialization returns strings.
The approved archive has maps {"0":66,"1":26}, {"1":92}, {"1":5,"2":179}.
Reproducing the old in-memory keys gives unequal Python dictionaries despite
identical canonical JSON. The new producer emits string keys explicitly.
No audit fields are removed, and no numerical tolerance is allowed. Exact type,
key, value and list-order comparisons are enforced, alongside the digest.
Audit replay and mismatch journals are written before loading the model.
The original failed run did not preserve its recomputed audit, so we cannot
prove that there were no additional differences until the real offline replay.
The new read-only CI uses the exact pinned archives and never trains or loads
the model. The training lock in main remains closed. Do not retry run 49752356708.
