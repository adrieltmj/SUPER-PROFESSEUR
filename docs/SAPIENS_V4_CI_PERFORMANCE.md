# V4 CI timeout correction
The previous integration run 49681980282 was cancelled during pytest,
after reaching 75% in Python 3.12. The configured job limit was ten
minutes. The V4 builders repeatedly regenerated all earlier corpora
and historic suites, multiplying the work. Cache deterministic
zero-argument builders within the process; return deep copies so
caller mutations cannot modify canonical data. Historical modules
themselves are unchanged. No seed, training row, scoring criterion
or timeout is intentionally changed. Tests cover mutation isolation
and canonical schedule commitments. Performance and full validation
remain subject to the new CI result. No optimizer or model download.
