# RC4 — local HTTP performance qualification

Start the guarded offline atelier on the test machine:

```sh
python -m super_professeur.professor_infinity_platform --serve --port 8000
```

In another terminal on the same device:

```sh
python -m super_professeur.professor_infinity_http_benchmark --rounds 10
python -m super_professeur.professor_infinity_http_benchmark --rounds 100 --workers 2 --max-seconds 120 --pause-ms 100
python -m pytest -q tests/test_professor_infinity_http_benchmark.py
```

The benchmark uses only fixed synthetic health, exact arithmetic and educational 3D mesh requests on IPv4 loopback. The second command requires the local resource policy to allow two workers. The admission limit is 600 requests and four workers; the time limit stops admitting batches, not a hard timeout for the whole process. Latency includes HTTP connection setup. Percentiles include unsuccessful requests; the error count is separately mandatory for a pass. Per-workload throughput uses total elapsed benchmark time, not isolated workload duration. Use --max-p95-ms only with a reviewed target-specific threshold.

Record commit, platform, Python versions, worker count, test limits, raw report and measured external server RSS separately. Repeat under representative load and thermal conditions. A short bounded benchmark is not prolonged stability evidence. No actual benchmark measurement, memory improvement, GPU performance or battery saving is asserted by adding this module. No remote targets, paid resources, model training or installer publication.
